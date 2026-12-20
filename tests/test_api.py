from fastapi.testclient import TestClient
from io import BytesIO
import main


client = TestClient(
    main.app,
    raise_server_exceptions=False
    )


class FakeResult:
    """Simulates the result returned by a database query."""

    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows


class FakeConnection:
    """Simulates a PostgreSQL database connection."""

    def __init__(self, pages):
        self.pages = pages

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        pass

    def execute(self, query, params):
        return FakeResult(self.pages)


def test_answer_endpoint_returns_grounded_answer(monkeypatch):
    pages = [
        {
            "revision_no": 2,
            "page_number": 2,
            "file_path": "data/specifications/office-renovation_fin-001_rev02.pdf",
            "page_text": "Apply 3 finish coats to gypsum board walls."
        }
    ]

    ranked_pages = [
        {
            **pages[0],
            "similarity_score": 0.85
        }
    ]

    monkeypatch.setattr(
        main,
        "connect_database",
        lambda: FakeConnection(pages)
    )

    monkeypatch.setattr(
        main,
        "rank_pages",
        lambda question, pages: ranked_pages
    )

    monkeypatch.setattr(
        main,
        "generate_grounded_answer",
        lambda question, results: "Three finish coats are required."
    )

    response = client.post(
        "/projects/office-renovation/documents/FIN-001/answer",
        json={
            "question": "How many finish coats are required?"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["answer"] == "Three finish coats are required."
    assert data["project_key"] == "office-renovation"
    assert data["document_code"] == "FIN-001"
    assert data["retrieval_model"] == main.MODEL_NAME
    assert data["generation_model"] == "gemini-2.5-flash"

    assert len(data["sources"]) == 1
    assert data["sources"][0]["revision_no"] == 2
    assert data["sources"][0]["page_number"] == 2
    assert data["sources"][0]["similarity_score"] == 0.85


def test_answer_endpoint_rejects_empty_question(monkeypatch):
    def unexpected_database_call():
        raise AssertionError("Database should not be called.")

    monkeypatch.setattr(
        main,
        "connect_database",
        unexpected_database_call
    )

    response = client.post(
        "/projects/office-renovation/documents/FIN-001/answer",
        json={
            "question": "   "
        }
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Enter a question."


def test_answer_endpoint_returns_404_when_no_pages_exist(monkeypatch):
    monkeypatch.setattr(
        main,
        "connect_database",
        lambda: FakeConnection([])
    )

    response = client.post(
        "/projects/office-renovation/documents/FIN-001/answer",
        json={
            "question": "How many finish coats are required?"
        }
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "No pages found in the latest approved revision."
    )


def test_answer_endpoint_handles_no_semantic_results(monkeypatch):
    pages = [
        {
            "revision_no": 2,
            "page_number": 2,
            "file_path": "data/specifications/office-renovation_fin-001_rev02.pdf",
            "page_text": "Apply 3 finish coats to gypsum board walls."
        }
    ]

    monkeypatch.setattr(
        main,
        "connect_database",
        lambda: FakeConnection(pages)
    )

    monkeypatch.setattr(
        main,
        "rank_pages",
        lambda question, pages: []
    )

    def unexpected_generation_call(question, results):
        raise AssertionError("Gemini should not be called.")

    monkeypatch.setattr(
        main,
        "generate_grounded_answer",
        unexpected_generation_call
    )

    response = client.post(
        "/projects/office-renovation/documents/FIN-001/answer",
        json={
            "question": "A question with no relevant results"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["answer"] == (
        "I could not find relevant information in the approved document."
    )
    assert data["sources"] == []

def test_answer_endpoint_rejects_missing_question():
    response = client.post(
        "/projects/office-renovation/documents/FIN-001/answer",
        json={}
    )

    assert response.status_code == 422


def test_answer_endpoint_handles_database_unavailable(monkeypatch):
    from fastapi import HTTPException

    def unavailable_database():
        raise HTTPException(
            status_code=503,
            detail="Check the PostgreSQL server and credentials."
        )

    monkeypatch.setattr(
        main,
        "connect_database",
        unavailable_database
    )

    response = client.post(
        "/projects/office-renovation/documents/FIN-001/answer",
        json={
            "question": "How many finish coats are required?"
        }
    )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Check the PostgreSQL server and credentials."
    )

def test_answer_endpoint_handles_gemini_failure(monkeypatch):
    pages = [
        {
            "revision_no": 2,
            "page_number": 2,
            "file_path": "data/specifications/office-renovation_fin-001_rev02.pdf",
            "page_text": "Apply 3 finish coats to gypsum board walls."
        }
    ]

    ranked_pages = [
        {
            **pages[0],
            "similarity_score": 0.85
        }
    ]

    monkeypatch.setattr(
        main,
        "connect_database",
        lambda: FakeConnection(pages)
    )

    monkeypatch.setattr(
        main,
        "rank_pages",
        lambda question, pages: ranked_pages
    )

    def failed_generation(question, results):
        raise RuntimeError("Gemini service unavailable.")

    monkeypatch.setattr(
        main,
        "generate_grounded_answer",
        failed_generation
    )

    response = client.post(
        "/projects/office-renovation/documents/FIN-001/answer",
        json={
            "question": "How many finish coats are required?"
        },
        # Prevent TestClient from re-raising the server exception.
    )

    assert response.status_code == 500
    
def test_preview_endpoint_rejects_invalid_pdf():
    response = client.post(
        "/documents/preview",
        files={
            "file": (
                "invalid.pdf",
                BytesIO(b"This is not a valid PDF."),
                "application/pdf"
            )
        }
    )

    assert response.status_code == 422
    assert response.json()["detail"] == (
        "Upload a readable, unencrypted PDF."
    )


def test_preview_endpoint_rejects_pdf_without_extractable_text():
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)

    pdf_buffer = BytesIO()
    writer.write(pdf_buffer)
    pdf_buffer.seek(0)

    response = client.post(
        "/documents/preview",
        files={
            "file": (
                "blank.pdf",
                pdf_buffer,
                "application/pdf"
            )
        }
    )

    assert response.status_code == 422
    assert response.json()["detail"] == (
        "The PDF has no extractable text."
    )