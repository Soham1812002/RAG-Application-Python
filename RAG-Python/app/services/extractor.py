"""File extraction utilities for text, markdown, and PDF documents."""

import io
from pathlib import Path
from typing import ClassVar

from fastapi import UploadFile
from pypdf import PdfReader

from app.core.errors import AppError


class UnsupportedFileTypeError(AppError):
    status_code = 400
    code = "unsupported_file_type"
    title = "Unsupported file type"


class FileExtractor:
    """Extracts text content from various file types."""

    SUPPORTED_EXTENSIONS: ClassVar[set[str]] = {".txt", ".md", ".markdown", ".pdf"}

    @classmethod
    async def extract_text(cls, file: UploadFile) -> str:
        filename = file.filename or "unknown"
        ext = Path(filename).suffix.lower()

        if ext not in cls.SUPPORTED_EXTENSIONS:
            supported = ", ".join(sorted(cls.SUPPORTED_EXTENSIONS))
            raise UnsupportedFileTypeError(
                f"File format '{ext}' is not supported. Supported: {supported}"
            )

        contents = await file.read()
        if not contents:
            raise AppError("Uploaded file is empty.")

        if ext in {".txt", ".md", ".markdown"}:
            try:
                text = contents.decode("utf-8")
            except UnicodeDecodeError:
                text = contents.decode("latin-1")
            return text.replace("\x00", "")

        if ext == ".pdf":
            try:
                pdf_reader = PdfReader(io.BytesIO(contents))
                extracted_pages: list[str] = []
                for page_num, page in enumerate(pdf_reader.pages):
                    page_text = page.extract_text() or ""
                    # Sanitize NUL bytes that PostgreSQL text fields forbid
                    page_text = page_text.replace("\x00", "").strip()
                    if page_text:
                        extracted_pages.append(f"--- Page {page_num + 1} ---\n{page_text}")
                text = "\n\n".join(extracted_pages)
                if not text.strip():
                    raise AppError("PDF file does not contain readable text.")
                return text
            except Exception as e:
                if isinstance(e, AppError):
                    raise
                raise AppError(f"Failed to read PDF document: {e}") from e

        raise UnsupportedFileTypeError(f"Unsupported extension: {ext}")
