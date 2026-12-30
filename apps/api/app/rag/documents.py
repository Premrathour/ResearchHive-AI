import hashlib
import json
import os
import re
import subprocess
import sys
from uuid import NAMESPACE_URL, uuid5

from fastapi import HTTPException, UploadFile

from app.config import API_DIR, Settings
from app.models import Document, DocumentStatus
from app.rag.chunks import clean


def read_pdf(file: UploadFile, settings: Settings) -> tuple[str, bytes, str]:
    filename = re.split(r"[/\\]", file.filename or "")[-1]
    if (
        file.content_type != "application/pdf"
        or not filename.lower().endswith(".pdf")
        or len(filename) > 255
        or not filename.isprintable()
    ):
        raise HTTPException(415, "Choose a PDF file")
    limit = settings.max_pdf_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, "PDF exceeds the upload limit")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(422, "Missing PDF header")
    return filename, data, hashlib.sha256(data).hexdigest()


def parse_pdf(filename: str, data: bytes, digest: str, settings: Settings) -> Document:
    try:
        process = subprocess.run(
            [
                sys.executable,
                "-I",
                str(API_DIR / "app" / "rag" / "pdf_worker.py"),
                str(settings.max_pdf_pages),
            ],
            env={
                k: v
                for k, v in os.environ.items()
                if k.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP", "TMPDIR", "LANG"}
            },
            cwd=API_DIR,
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=20,
            check=True,
        )
        parsed = json.loads(process.stdout)
    except (subprocess.SubprocessError, ValueError):
        raise HTTPException(422, "PDF parsing failed or exceeded its budget") from None
    if "error" in parsed:
        raise HTTPException(422, parsed["error"])
    pages = parsed["pages"]
    status = DocumentStatus.ready
    if not any(clean(page) for page in pages):
        status = DocumentStatus.needs_ocr if parsed["ocr_pages"] else DocumentStatus.empty
    return Document(
        id=uuid5(NAMESPACE_URL, "pdf:" + digest),
        filename=filename,
        sha256=digest,
        pdf=data,
        size_bytes=len(data),
        status=status,
        page_count=len(pages),
        title=clean(parsed["details"].get("title", "")) or filename,
        **parsed,
    )
