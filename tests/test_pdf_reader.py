
from pathlib import Path

import pytest
from pypdf import PdfWriter
from pypdf.errors import PdfReadError

from pdf_reader import extract_pages


def create_test_pdf(pdf_path: Path) -> None:
    """Create a PDF containing two blank pages."""

    writer = PdfWriter()

    writer.add_blank_page(width=595, height=842)
    writer.add_blank_page(width=595, height=842)

    with pdf_path.open("wb") as file:
        writer.write(file)


def test_extract_pages_returns_correct_page_numbers(tmp_path):
    pdf_path = tmp_path / "test.pdf"
    create_test_pdf(pdf_path)

    pages = extract_pages(pdf_path)

    assert len(pages) == 2
    assert pages[0][0] == 1
    assert pages[1][0] == 2


def test_extract_pages_handles_blank_pages(tmp_path):
    pdf_path = tmp_path / "blank.pdf"
    create_test_pdf(pdf_path)

    pages = extract_pages(pdf_path)

    assert pages == [(1, ""), (2, "")]


def test_extract_pages_rejects_invalid_pdf(tmp_path):
    pdf_path = tmp_path / "invalid.pdf"
    pdf_path.write_text("This is not a PDF file.")

    with pytest.raises(PdfReadError):
        extract_pages(pdf_path)


def test_extract_pages_raises_error_for_missing_file(tmp_path):
    pdf_path = tmp_path / "missing.pdf"

    with pytest.raises(FileNotFoundError):
        extract_pages(pdf_path)
