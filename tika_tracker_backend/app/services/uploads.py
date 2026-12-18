"""Small file uploads kept in the database (licence documents, payment slips). The type is checked from the bytes,
never from the file name or the browser's content type."""
from fastapi import HTTPException, UploadFile

_MAGIC = {b"%PDF-": "application/pdf", b"\xff\xd8\xff": "image/jpeg", b"\x89PNG\r\n\x1a\n": "image/png"}


async def read_document(upload: UploadFile | None, max_bytes: int = 2 * 1024 * 1024) -> tuple[str, bytes] | None:
    if upload is None:
        return None
    data = await upload.read(max_bytes + 1)
    if not data:
        return None
    if len(data) > max_bytes:
        raise HTTPException(413, f"The file is larger than {max_bytes // (1024 * 1024)} MB")
    for magic, mime in _MAGIC.items():
        if data.startswith(magic):
            return mime, data
    raise HTTPException(415, "Use a PDF, JPEG or PNG file")
