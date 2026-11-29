"""ASGI boundary for synchronous Scientia service handlers."""
from contextvars import ContextVar
from functools import wraps
import json
from pathlib import Path
import re
from types import SimpleNamespace

from fastapi import APIRouter, Request
from starlette.exceptions import HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, StrictStr, StringConstraints
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException
from starlette.responses import FileResponse, JSONResponse
from typing import Annotated



BoundedText = Annotated[StrictStr, StringConstraints(max_length=4000)]


class QueryFields(BaseModel):
    model_config = ConfigDict(extra="allow")
    question: BoundedText = ""
    query: BoundedText = ""
    message: BoundedText = ""
    session_id: BoundedText = ""
    document_id: BoundedText = ""
    agent: BoundedText = ""
    equation: BoundedText = ""
    topic: BoundedText = ""
    prompt: BoundedText = ""


class ApiError(BaseModel):
    error: str
    code: str
    details: dict
    status: int


PUBLIC_PATHS = {
    "/health", "/api/health", "/api/system/health", "/api/system/readiness",
    "/api/auth/login", "/api/auth/register", "/docs", "/docs/oauth2-redirect",
    "/redoc", "/openapi.json",
}


class RequestData:
    def __init__(self, raw: Request):
        self.raw = raw
        self.headers = raw.headers
        self.path = raw.url.path
        self.method = raw.method
        self.args = raw.query_params
        self.remote_addr = raw.client.host if raw.client else None
        content_type = raw.headers.get("content-type", "").split(";", 1)[0].lower()
        self.is_json = content_type == "application/json" or content_type.endswith("+json")
        self.is_form = content_type in {"multipart/form-data", "application/x-www-form-urlencoded"}
        self.content_length = 0
        self.json_data = None
        self.form = {}
        self.files = {}

    async def load(self, limit):
        if self.is_form:
            exceeded_limit = False

            async def receive():
                nonlocal exceeded_limit
                message = await self.raw.receive()
                self.content_length += len(message.get("body", b""))
                if self.content_length > limit:
                    exceeded_limit = True
                    # Starlette closes partially spooled files on this exception.
                    raise MultiPartException("Request body exceeds the permitted size.")
                return message

            form_request = Request(self.raw.scope, receive)
            try:
                self.form = await form_request.form(max_files=2, max_fields=16)
            except (HTTPException, MultiPartException) as exc:
                if exceeded_limit:
                    raise HTTPException(413, "Request body exceeds the permitted size.") from exc
                raise
            self.files = {key: value for key, value in self.form.items() if isinstance(value, UploadFile)}
            return

        body = bytearray()
        async for chunk in self.raw.stream():
            self.content_length += len(chunk)
            if self.content_length > limit:
                raise HTTPException(413, "Request body exceeds the permitted size.")
            if self.is_json:
                body.extend(chunk)
        if self.is_json:
            try:
                self.json_data = json.loads(body)
            except (ValueError, RecursionError):
                pass

    async def close(self):
        if hasattr(self.form, "close"):
            await self.form.close()

    def get_json(self, silent=False):
        if not self.is_json and not silent:
            raise HTTPException(415, "Request content type must be JSON.")
        return self.json_data


request_context = ContextVar("request_context")
state_context = ContextVar("state_context")


class ContextAttributes:
    def __init__(self, context):
        object.__setattr__(self, "_context", context)

    def __getattr__(self, name):
        return getattr(self._context.get(), name)

    def __setattr__(self, name, value):
        setattr(self._context.get(), name, value)


request = ContextAttributes(request_context)
g = ContextAttributes(state_context)


def bind_request(raw):
    data = RequestData(raw)
    return data, request_context.set(data), state_context.set(SimpleNamespace())


def jsonify(payload=None, **fields):
    return JSONResponse(jsonable_encoder(fields if payload is None else payload))


def to_response(result):
    if isinstance(result, tuple):
        response, status = result
        response.status_code = status
        return response
    return result


def send_file(path, *, mimetype=None, download_name=None, as_attachment=False, max_age=None):
    return FileResponse(
        path, media_type=mimetype, filename=download_name,
        content_disposition_type="attachment" if as_attachment else "inline",
        headers={"Cache-Control": f"max-age={max_age}"} if max_age is not None else None,
    )


def send_from_directory(directory, filename, *, mimetype):
    root = Path(directory).resolve()
    path = (root / filename).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise HTTPException(404, "File not found.")
    return send_file(path, mimetype=mimetype)


class ServiceRouter(APIRouter):
    """Register existing synchronous handlers as native FastAPI operations."""

    def route(self, path, *, methods=None, endpoint=None):
        path = re.sub(r"<int:(\w+)>", r"{\1:int}", path)
        path = re.sub(r"<(\w+)>", r"{\1}", path)

        def register(handler):
            @wraps(handler)
            def invoke(*args, **kwargs):
                return to_response(handler(*args, **kwargs))

            for method in methods or ["GET"]:
                security = [] if path in PUBLIC_PATHS else [{"SessionBearer": []}]
                responses = {} if path in PUBLIC_PATHS else {401: {"model": ApiError}}
                self.add_api_route(
                    path, invoke, methods=[method], name=endpoint or handler.__name__,
                    response_model=None, responses=responses, openapi_extra={"security": security},
                )
                if method == "GET":
                    self.add_api_route(path, invoke, methods=["HEAD"], name=endpoint or handler.__name__, include_in_schema=False)
            return handler
        return register

    def get(self, path):
        return self.route(path, methods=["GET"])

    def post(self, path):
        return self.route(path, methods=["POST"])
