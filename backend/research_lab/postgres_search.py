"""Versioned, owner-constrained exact and HNSW searches without model loading."""
import json
from math import isfinite
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

TextID = Annotated[str, StringConstraints(min_length=1, max_length=200)]
Vector = Annotated[list[float], Field(min_length=1, max_length=2000)]
Kind = Literal["paper", "chunk", "claim", "figure", "evidence"]


class Space(BaseModel):
    model: TextID
    model_revision: TextID
    kind: Kind


class Embedding(Space):
    source_id: TextID
    document_id: TextID | None = None
    content_checksum: Annotated[str, StringConstraints(pattern="^[0-9a-f]{64}$")]
    embedding: Vector
    metadata: dict = Field(default_factory=dict)


class VectorQuery(Space):
    embedding: Vector
    top_k: Annotated[int, Field(ge=1, le=100)] = 5
    document_id: TextID | None = None
    metric: Literal["cosine", "inner_product"] = "cosine"
    method: Literal["exact", "hnsw"] = "exact"


class EmbeddingKey(Space):
    source_id: TextID
    dimensions: Annotated[int, Field(ge=1, le=2000)]


def vector_text(values):
    if not all(isfinite(value) and abs(value) <= 3e38 for value in values) or not any(values):
        raise ValueError("Provide finite, nonzero embedding values within float32 range.")
    return "[" + ",".join(map(str, values)) + "]"


def put(connection, owner, item):
    vector = vector_text(item.embedding)
    metadata = json.dumps(item.metadata, separators=(",", ":"), allow_nan=False)
    if len(metadata.encode()) > 4096:
        raise ValueError("Embedding metadata exceeds 4 KiB.")
    if item.document_id is not None and not connection.execute(
        "SELECT 1 FROM documents WHERE user_id=? AND id=? FOR KEY SHARE", (owner, item.document_id)
    ).fetchone():
        raise LookupError("Document not found.")
    connection.execute("""
        INSERT INTO research_embeddings
            (owner_id,kind,source_id,document_id,model,model_revision,dimensions,content_checksum,embedding,metadata)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, CAST(? AS vector), CAST(? AS jsonb))
        ON CONFLICT (owner_id,kind,source_id,model,model_revision,dimensions)
        DO UPDATE SET document_id=excluded.document_id, content_checksum=excluded.content_checksum,
            embedding=excluded.embedding, metadata=excluded.metadata, created_at=current_timestamp
    """, (owner, item.kind, item.source_id, item.document_id, item.model, item.model_revision,
          len(item.embedding), item.content_checksum, vector, metadata))


def delete(connection, owner, item):
    return connection.execute("""
        DELETE FROM research_embeddings WHERE owner_id=? AND kind=? AND source_id=?
            AND model=? AND model_revision=? AND dimensions=?
    """, (owner, item.kind, item.source_id, item.model, item.model_revision, item.dimensions)).rowcount == 1


def search(connection, owner, query):
    dimensions = len(query.embedding)
    vector = vector_text(query.embedding)
    operator = "<=>" if query.metric == "cosine" else "<#>"
    where = "WHERE owner_id=? AND kind=? AND model=? AND model_revision=?"
    values = [vector, owner, query.kind, query.model, query.model_revision]
    if query.method == "hnsw":
        if dimensions != 384 or query.metric != "cosine":
            raise ValueError("HNSW is available for 384-dimensional cosine searches.")
        distance = "embedding::vector(384) <=> CAST(? AS vector(384))"
        where += " AND dimensions=384"
    else:
        # The materialized tenant/model subset keeps exact search independent of the ANN index.
        distance = f"embedding {operator} CAST(? AS vector)"
        where += " AND dimensions=?"
        values.append(dimensions)
    if query.document_id is not None:
        where += " AND document_id=?"
        values.append(query.document_id)
    if query.method == "hnsw":
        sql = f"""SELECT source_id, document_id, content_checksum, {distance} AS distance
                  FROM research_embeddings {where} ORDER BY distance LIMIT ?"""
    else:
        sql = f"""SELECT source_id, document_id, content_checksum, {distance} AS distance
                  FROM (SELECT * FROM research_embeddings {where} OFFSET 0) AS matching
                  ORDER BY distance, source_id LIMIT ?"""
    return [dict(row) for row in connection.execute(sql, (*values, query.top_k))]


def full_text(connection, owner, query, top_k):
    return [dict(row) for row in connection.execute("""
        WITH q AS (SELECT plainto_tsquery('english', ?) AS terms)
        SELECT chunks.id, chunks.document_id, chunks.content,
               ts_rank(to_tsvector('english', chunks.content), q.terms) AS score
        FROM chunks JOIN documents ON documents.id=chunks.document_id CROSS JOIN q
        WHERE documents.user_id=? AND to_tsvector('english', chunks.content) @@ q.terms
        ORDER BY score DESC, chunks.id LIMIT ?
    """, (query, owner, top_k))]
