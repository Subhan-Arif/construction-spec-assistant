from pydantic import BaseModel

from grounded_answer import generate_grounded_answer

from os import getenv
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory


import psycopg
from fastapi import FastAPI, HTTPException, UploadFile
from psycopg.rows import dict_row
from pypdf.errors import PdfReadError

from pdf_reader import extract_pages
from semantic_search import MODEL_NAME, rank_pages

app = FastAPI(title="Construction Specification Assistant")

class AnswerRequest(BaseModel):
    question: str

PROJECT_ROOT = Path(__file__).resolve().parent
SPECIFICATIONS_DIR = (PROJECT_ROOT / "data" / "specifications").resolve()
LATEST_APPROVED_PAGES_SQL = """
    WITH latest_approved AS (
        SELECT r.document_id, r.revision_no, r.file_path
        FROM documents AS d
        JOIN document_revisions AS r ON r.document_id = d.document_id
        WHERE d.project_key = %s
          AND d.document_code = %s
          AND r.status = 'approved'
        ORDER BY r.revision_no DESC
        LIMIT 1
    )
    SELECT p.revision_no, p.page_number, a.file_path, p.page_text
    FROM document_pages AS p
    JOIN latest_approved AS a
        ON p.document_id = a.document_id AND p.revision_no = a.revision_no
"""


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


@app.get("/projects/{project_key}/documents/{document_code}/search")
def search_pages(project_key: str, document_code: str, keyword: str):
    """Find pages containing a keyword in the latest approved revision."""
    keyword = keyword.strip()
    if not keyword:
        raise HTTPException(status_code=422, detail="Enter a search keyword.")

    # Keep the keyword literal when it contains SQL pattern characters.
    escaped_keyword = keyword.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    pattern = f"%{escaped_keyword}%"

    with connect_database() as connection:
        matches = connection.execute(
            LATEST_APPROVED_PAGES_SQL
            + "WHERE p.page_text ILIKE %s ESCAPE '!' ORDER BY p.page_number",
            (project_key, document_code, pattern),
        ).fetchall()

    return {
        "project_key": project_key,
        "document_code": document_code,
        "keyword": keyword,
        "match_count": len(matches),
        "matches": matches,
    }


@app.get("/projects/{project_key}/documents/{document_code}/semantic-search")
def semantic_search(project_key: str, document_code: str, question: str):
    """Rank the latest approved revision's pages by similarity to a question."""
    question = question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Enter a question.")

    with connect_database() as connection:
        pages = connection.execute(
            LATEST_APPROVED_PAGES_SQL
            + "WHERE btrim(p.page_text) <> '' ORDER BY p.page_number",
            (project_key, document_code),
        ).fetchall()

    results = rank_pages(question, pages)
    return {
        "project_key": project_key,
        "document_code": document_code,
        "question": question,
        "model": MODEL_NAME,
        "result_count": len(results),
        "results": results,
    }

@app.post("/projects/{project_key}/documents/{document_code}/answer")
def answer_question(
    project_key: str,
    document_code: str,
    request: AnswerRequest
):
    """
    Answer a question using retrieved pages from the latest approved revision.
    """

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=422,
            detail="Enter a question."
        )

    # Step 1: Retrieve pages from the latest approved revision.
    with connect_database() as connection:
        pages = connection.execute(
            LATEST_APPROVED_PAGES_SQL
            + "WHERE btrim(p.page_text) <> '' ORDER BY p.page_number",
            (project_key, document_code),
        ).fetchall()

    if not pages:
        raise HTTPException(
            status_code=404,
            detail="No pages found in the latest approved revision."
        )

    # Step 2: Rank pages using semantic search.
    results = rank_pages(question, pages)

    if not results:
        return {
            "project_key": project_key,
            "document_code": document_code,
            "question": question,
            "answer": "I could not find relevant information in the approved document.",
            "sources": []
        }

    # Step 3: Generate an answer using Gemini.
    answer = generate_grounded_answer(question, results)

    # Step 4: Return the answer and its source metadata.
    sources = [
        {
            "revision_no": page["revision_no"],
            "page_number": page["page_number"],
            "file_path": page["file_path"],
            "similarity_score": page["similarity_score"]
        }
        for page in results
    ]

    return {
        "project_key": project_key,
        "document_code": document_code,
        "question": question,
        "answer": answer,
        "retrieval_model": MODEL_NAME,
        "generation_model": "gemini-2.5-flash",
        "sources": sources
    }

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
