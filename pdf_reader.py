from argparse import ArgumentParser
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError


def extract_pages(pdf_path: Path) -> list[tuple[int, str]]:
    """Return each PDF page's number and extracted text."""
    with PdfReader(pdf_path) as reader:
        if reader.is_encrypted:
            raise PdfReadError("The PDF is encrypted.")

        pages = []
        for page_number, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            pages.append((page_number, text))

    return pages


def main() -> None:
    parser = ArgumentParser(description="Extract text from a PDF page by page.")
    parser.add_argument("pdf_path", type=Path, help="Path to a PDF file")
    args = parser.parse_args()

    try:
        pages = extract_pages(args.pdf_path)
    except (OSError, PdfReadError) as error:
        parser.exit(1, f"Could not read {args.pdf_path}. {error}\n")

    for page_number, text in pages:
        print(f"\n--- Page {page_number} ---")
        print(text or "[No extractable text]")


if __name__ == "__main__":
    main()
