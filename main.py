from os import getenv
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory

import psycopg
from fastapi import FastAPI, HTTPException, UploadFile
from psycopg.rows import dict_row
from pypdf.errors import PdfReadError

from pdf_reader import extract_pages

app = FastAPI(title="Construction Specification Assistant")
PROJECT_ROOT = Path(__file__).resolve().parent
SPECIFICATIONS_DIR = (PROJECT_ROOT / "data" / "specifications").resolve()


def connect_database():
    try:
        return psycopg.connect(
            host=getenv("PGHOST", "127.0.0.1"),
            dbname=getenv("PGDATABASE", "construction_specs"),
            user=getenv("PGUSER", "postgres"),
            connect_timeout=5,
            row_factory=dict_row,
        )
    except psycopg.OperationalError as error:
        raise HTTPException(
            status_code=503, detail="Check the PostgreSQL server and credentials."
        ) from error


def read_pdf_pages(pdf_path: Path) -> list[tuple[int, str]]:
    try:
        pages = extract_pages(pdf_path)
    except PdfReadError as error:
        raise HTTPException(
            status_code=422, detail="Upload a readable, unencrypted PDF."
        ) from error

    if not any(text for _, text in pages):
        raise HTTPException(
            status_code=422, detail="The PDF has no extractable text."
        )
    return pages


@app.post("/documents/preview")
def preview_document(file: UploadFile):
    """Extract page text from an uploaded specification PDF."""
    with TemporaryDirectory() as directory:
        pdf_path = Path(directory) / "document.pdf"
        with pdf_path.open("wb") as destination:
            copyfileobj(file.file, destination)

        pages = read_pdf_pages(pdf_path)

    return {
        "filename": file.filename,
        "page_count": len(pages),
        "pages": [
            {"page_number": page_number, "text": text}
            for page_number, text in pages
        ],
    }


@app.get("/projects/{project_key}/documents")
def list_documents(project_key: str):
    """List the registered document revisions for a project."""
    with connect_database() as connection:
        revisions = connection.execute(
            """
            SELECT d.document_code, d.title, r.revision_no, r.status, r.file_path
            FROM documents AS d
            JOIN document_revisions AS r ON r.document_id = d.document_id
            WHERE d.project_key = %s
            ORDER BY d.document_code, r.revision_no
            """,
            (project_key,),
        ).fetchall()
    return {"project_key": project_key, "revisions": revisions}


@app.post("/projects/{project_key}/documents/{document_code}/revisions/{revision_no}/index")
def index_revision(project_key: str, document_code: str, revision_no: int):
    """Read the registered PDF and save its page text to PostgreSQL."""
    with connect_database() as connection:
        # Serialize indexing requests for the same revision.
        revision = connection.execute(
            """
            SELECT r.document_id, r.file_path
            FROM documents AS d
            JOIN document_revisions AS r ON r.document_id = d.document_id
            WHERE d.project_key = %s AND d.document_code = %s AND r.revision_no = %s
            FOR UPDATE OF r
            """,
            (project_key, document_code, revision_no),
        ).fetchone()
        if revision is None:
            raise HTTPException(status_code=404, detail="Document revision not found.")

        pdf_path = (PROJECT_ROOT / revision["file_path"]).resolve()
        if not pdf_path.is_relative_to(SPECIFICATIONS_DIR) or not pdf_path.is_file():
            raise HTTPException(status_code=404, detail="Registered PDF not found.")

        pages = read_pdf_pages(pdf_path)
        document_id = revision["document_id"]
        connection.execute(
            "DELETE FROM document_pages WHERE document_id = %s AND revision_no = %s",
            (document_id, revision_no),
        )
        with connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO document_pages (document_id, revision_no, page_number, page_text)
                VALUES (%s, %s, %s, %s)
                """,
                [(document_id, revision_no, number, text) for number, text in pages],
            )

    return {
        "project_key": project_key,
        "document_code": document_code,
        "revision_no": revision_no,
        "pages_saved": len(pages),
    }
