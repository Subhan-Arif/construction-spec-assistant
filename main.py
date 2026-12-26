# Standard library
from pathlib import Path
from tempfile import TemporaryDirectory

# Third-party
import psycopg
from fastapi import FastAPI, HTTPException, UploadFile, Query, Path as APIPath
from psycopg.rows import dict_row
from pydantic import BaseModel, Field, field_validator
from pypdf.errors import PdfReadError

# Local application
from config import PGHOST, PGDATABASE, PGUSER, PGPASSWORD
from grounded_answer import generate_grounded_answer
from logging_config import configure_logging, get_logger
from pdf_reader import extract_pages
from semantic_search import MODEL_NAME, rank_pages


#configuration constant sections
MAX_PDF_SIZE = 10 * 1024 * 1024

app = FastAPI(title="Construction Specification Assistant")
configure_logging()
logger = get_logger(__name__)

@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy"}

class AnswerRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Question cannot contain only whitespace.")

        return value.strip()

class PreviewPage(BaseModel):
    page_number: int
    text: str


class DocumentPreviewResponse(BaseModel):
    filename: str
    page_count: int
    pages: list[PreviewPage]
    
class DocumentRevision(BaseModel):
    document_code: str
    title: str
    revision_no: int
    status: str
    


class ListDocumentsResponse(BaseModel):
    project_key: str
    revisions: list[DocumentRevision]
    
class SearchMatch(BaseModel):
    revision_no: int
    page_number: int
    page_text: str


class SearchPagesResponse(BaseModel):
    project_key: str
    document_code: str
    keyword: str
    match_count: int
    matches: list[SearchMatch]
    
class SemanticSearchResult(BaseModel):
    revision_no: int
    page_number: int
    page_text: str
    similarity_score: float


class SemanticSearchResponse(BaseModel):
    project_key: str
    document_code: str
    question: str
    model: str
    result_count: int
    results: list[SemanticSearchResult]
    
class AnswerSource(BaseModel):
    revision_no: int
    page_number: int
    similarity_score: float


class AnswerResponse(BaseModel):
    project_key: str
    document_code: str
    question: str
    answer: str
    retrieval_model: str
    generation_model: str
    sources: list[AnswerSource]
    
class IndexRevisionResponse(BaseModel):
    project_key: str
    document_code: str
    revision_no: int
    pages_saved: int
    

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
    logger.debug("Attempting PostgreSQL connection.")

    try:
        connection = psycopg.connect(
            host=PGHOST,
            dbname=PGDATABASE,
            user=PGUSER,
            password=PGPASSWORD,
            connect_timeout=5,
            row_factory=dict_row,
        )

        logger.debug("PostgreSQL connection established.")
        return connection

    except psycopg.OperationalError as error:
        logger.exception("PostgreSQL connection failed.")

        raise HTTPException(
            status_code=503,
            detail="Check the PostgreSQL server and credentials."
        ) from error


def read_pdf_pages(pdf_path: Path) -> list[tuple[int, str]]:
    try:
        pages = extract_pages(pdf_path)
    except PdfReadError as error:
        raise HTTPException(
            status_code=422,
            detail="Upload a readable, unencrypted PDF."
        ) from error

    if not pages:
        raise HTTPException(
            status_code=422,
            detail="The PDF contains no pages."
        )

    if not any(text.strip() for _, text in pages):
        raise HTTPException(
            status_code=422,
            detail="The PDF has no extractable text."
        )

    return pages

@app.post(
    "/documents/preview",
    summary="Preview Document",
    description=(
        "Upload a PDF specification document to extract its page text. "
        "This endpoint previews the extracted content without saving "
        "or indexing the document in the database. "
        "Maximum upload size: 10 MB."
    ),
    response_model=DocumentPreviewResponse,
    responses={
        413: {
            "description": "PDF file exceeds the 10 MB upload limit."
        },
        422: {
            "description": "Invalid file extension or validation error."
        }
    }
)
def preview_document(file: UploadFile):
    """Extract page text from an uploaded specification PDF."""

    try:
        if not file.filename or Path(file.filename).suffix.lower() != ".pdf":
            raise HTTPException(
                status_code=422,
                detail="Upload a file with a .pdf extension."
            )

        file_size = 0

        with TemporaryDirectory() as directory:
            pdf_path = Path(directory) / "document.pdf"

            with pdf_path.open("wb") as destination:
                while chunk := file.file.read(1024 * 1024):
                    file_size += len(chunk)

                    if file_size > MAX_PDF_SIZE:
                        raise HTTPException(
                            status_code=413,
                            detail="PDF file exceeds the 10 MB upload limit."
                        )

                    destination.write(chunk)

            pages = read_pdf_pages(pdf_path)

        return {
            "filename": file.filename,
            "page_count": len(pages),
            "pages": [
                {"page_number": page_number, "text": text}
                for page_number, text in pages
            ],
        }

    finally:
        file.file.close()

@app.get(
    "/projects/{project_key}/documents",
    summary="List Documents",
    description=(
        "Retrieve all registered document revisions for a project. "
        "Returns document codes, titles, revision numbers, and statuses. "
        "Revisions are ordered by document code and revision number."
    ),
    response_model=ListDocumentsResponse,
)
def list_documents(project_key: str):
    """List the registered document revisions for a project."""
    
    logger.info(
        "Retrieving document revisions for project: %s",
        project_key
        )
    
    
    with connect_database() as connection:
        revisions = connection.execute(
            """
            SELECT d.document_code, d.title, r.revision_no, r.status
            FROM documents AS d
            JOIN document_revisions AS r ON r.document_id = d.document_id
            WHERE d.project_key = %s
            ORDER BY d.document_code, r.revision_no
            """,
            (project_key,),
        ).fetchall()
        
        logger.info(
            "Retrieved %s document revisions for project: %s",
            len(revisions),
            project_key
            )
        
    return {"project_key": project_key, "revisions": revisions}


@app.get(
    "/projects/{project_key}/documents/{document_code}/search",
    summary="Search Pages",
    description=(
        "Find pages containing a keyword in the latest approved "
        "revision of a document. The search is case-insensitive "
        "and returns matching page numbers and extracted text."
    ),
    response_model=SearchPagesResponse,
)
def search_pages(project_key: str, document_code: str, keyword: str = Query(min_length=1, max_length=200)):
    """Find pages containing a keyword in the latest approved revision."""
    keyword = keyword.strip()
    if not keyword:
        raise HTTPException(status_code=422, detail="Enter a search keyword.")
    
    logger.info(
        "Keyword search started: project=%s, document=%s",
        project_key,
        document_code
        )

    # Keep the keyword literal when it contains SQL pattern characters.
    escaped_keyword = keyword.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    pattern = f"%{escaped_keyword}%"

    with connect_database() as connection:
        matches = connection.execute(
            LATEST_APPROVED_PAGES_SQL
            + "WHERE p.page_text ILIKE %s ESCAPE '!' ORDER BY p.page_number",
            (project_key, document_code, pattern),
        ).fetchall()
    
    logger.info(
        "Keyword search completed: %s matches found for document %s",
        len(matches),
        document_code
        )

    return {
        "project_key": project_key,
        "document_code": document_code,
        "keyword": keyword,
        "match_count": len(matches),
        "matches": matches,
    }


@app.get(
    "/projects/{project_key}/documents/{document_code}/semantic-search",
    summary="Semantic Search",
    description=(
        "Rank pages from the latest approved document revision "
        "by semantic similarity to a question. Uses the configured "
        "embedding model and cosine similarity to return up to "
        "three relevant pages, including their similarity scores."
    ),
    response_model=SemanticSearchResponse,
)
def semantic_search(project_key: str, document_code: str, question: str =Query(min_length=1,max_length=2000)):
    """Rank the latest approved revision's pages by similarity to a question."""
    question = question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Enter a question.")
    
    logger.info(
        "Semantic search started: project=%s, document=%s",
        project_key,
        document_code
        )

    with connect_database() as connection:
        pages = connection.execute(
            LATEST_APPROVED_PAGES_SQL
            + "WHERE btrim(p.page_text) <> '' ORDER BY p.page_number",
            (project_key, document_code),
        ).fetchall()

    results = rank_pages(question, pages)
    
    logger.info(
        "Semantic search completed: %s results returned for document %s",
        len(results),
        document_code
        )
    
    return {
        "project_key": project_key,
        "document_code": document_code,
        "question": question,
        "model": MODEL_NAME,
        "result_count": len(results),
        "results": results,
    }

@app.post(
    "/projects/{project_key}/documents/{document_code}/answer",
    summary="Answer Question",
    description=(
        "Answer a question using information retrieved from the "
        "latest approved document revision. Uses semantic search "
        "to retrieve relevant pages and Gemini to generate a "
        "grounded answer. Returns source metadata for traceability."
    ),
    response_model=AnswerResponse,
    responses={
        404: {
            "description": "No pages found in the latest approved revision."
        },
        503: {
            "description": "Answer generation service is temporarily unavailable."
        }
    }
)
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
    logger.info(
    "Answer request started: project=%s, document=%s",
    project_key,
    document_code
    )
    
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
        logger.info(
            "Answer request completed with no relevant results: project=%s, document=%s",
            project_key,
            document_code
        )
        return {
            "project_key": project_key,
            "document_code": document_code,
            "question": question,
            "answer": "I could not find relevant information in the approved document.",
            "retrieval_model": MODEL_NAME,
            "generation_model": "gemini-2.5-flash",
            "sources": []
        }

    # Step 3: Generate an answer using Gemini.
    
    try:
        answer = generate_grounded_answer(question, results)
        
    except RuntimeError as error:
        logger.error("Answer generation unavailable: %s", error)
        
        raise HTTPException(
            status_code=503,
            detail="Answer generation service is temporarily unavailable."
        ) from error
    
    logger.info(
    "Answer generation completed: project=%s, document=%s",
    project_key,
    document_code
    )

    # Step 4: Return the answer and its source metadata.
    sources = [
        {
            "revision_no": page["revision_no"],
            "page_number": page["page_number"],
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

@app.post(
    "/projects/{project_key}/documents/{document_code}/revisions/{revision_no}/index",
    summary="Index Revision",
    description=(
        "Read the registered PDF for a specific document revision, "
        "extract its page text, and save the extracted pages to "
        "PostgreSQL. Existing indexed pages for that revision "
        "are replaced."
    ),
    response_model=IndexRevisionResponse,
    responses={
        404: {
            "description": (
                "Document revision or registered PDF not found."
            )
        }
    }
)
def index_revision(project_key: str, document_code: str, revision_no: int = APIPath(gt=0)):
    """Read the registered PDF and save its page text to PostgreSQL."""
    
    logger.info(
        "Revision indexing started: project=%s, document=%s, revision=%s",
        project_key,
        document_code,
        revision_no
        )
    try:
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
                logger.warning(
                    "Revision not found: project=%s, document=%s, revision=%s",
                    project_key,
                    document_code,
                    revision_no
                    )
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
                
        logger.info(
            "Revision indexing completed: project=%s, document=%s, revision=%s, pages_saved=%s",
            project_key,
            document_code,
            revision_no,
            len(pages)
            )
    except HTTPException:
        raise
    
    except Exception:
        logger.exception(
            "Revision indexing failed: project=%s, document=%s, revision=%s",
            project_key,
            document_code,
            revision_no
        )
        raise

    return {
        "project_key": project_key,
        "document_code": document_code,
        "revision_no": revision_no,
        "pages_saved": len(pages),
    }
