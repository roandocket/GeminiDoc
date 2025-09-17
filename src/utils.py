import mimetypes
import os
from typing import Tuple

from pypdf import PdfReader


def get_pdf_stats(file_path: str) -> Tuple[int, int, str]:
    file_size = os.path.getsize(file_path)
    mime, _ = mimetypes.guess_type(file_path)
    if mime is None:
        mime = "application/pdf"

    num_pages = 0
    try:
        reader = PdfReader(file_path)
        num_pages = len(reader.pages)
    except Exception:
        num_pages = 0

    return file_size, num_pages, mime


def read_text_file(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def basename_no_ext(path: str) -> str:
    return os.path.splitext(os.path.basename(path))[0]

