import asyncio
from pathlib import Path
from services import distributed
from services.pdf_queue import lease


async def process(key, owner, token, data):
    from app import UPLOAD_FOLDER, process_saved_pdf
    name, saved = data['_pdf']
    path = UPLOAD_FOLDER / saved
    if not owner or saved != Path(saved).name or path.is_symlink() or path.suffix.lower() != '.pdf':
        raise ValueError('Invalid job')
    state = lease.set((key, token))
    try:
        result = await asyncio.to_thread(process_saved_pdf, path, name, saved, owner, key)
        return {'result': result}
    finally:
        lease.reset(state)


if __name__ == '__main__':
    from app import db
    db.verify_schema()
    asyncio.run(distributed.work(process))
