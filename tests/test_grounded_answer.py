
from types import SimpleNamespace

import pytest

from grounded_answer import generate_grounded_answer


class FakeGeminiClient:
    """Fake Gemini client for automated testing."""

    def __init__(self, response_text):
        self.response_text = response_text
        self.closed = False
        self.received_model = None
        self.received_prompt = None

        self.models = self

    def generate_content(self, model, contents):
        self.received_model = model
        self.received_prompt = contents

        return SimpleNamespace(text=self.response_text)

    def close(self):
        self.closed = True


def test_empty_pages_return_fallback_message(monkeypatch):
    def unexpected_client_call(**kwargs):
        raise AssertionError("Gemini should not be called.")

    monkeypatch.setattr(
        "grounded_answer.genai.Client",
        unexpected_client_call
    )

    answer = generate_grounded_answer("Test question", [])

    assert answer == (
        "I could not find relevant information in the approved document."
    )


def test_generate_grounded_answer_uses_context_and_question(monkeypatch):
    fake_client = FakeGeminiClient(
        "  Three finish coats are required.  "
    )

    monkeypatch.setattr(
        "grounded_answer.genai.Client",
        lambda **kwargs: fake_client
    )

    pages = [
        {
            "revision_no": 2,
            "page_number": 2,
            "page_text": "Apply 3 finish coats to gypsum board walls."
        }
    ]

    question = "How many finish coats are required?"

    answer = generate_grounded_answer(question, pages)

    assert answer == "Three finish coats are required."
    assert fake_client.received_model == "gemini-2.5-flash"
    assert question in fake_client.received_prompt
    assert "Apply 3 finish coats" in fake_client.received_prompt
    assert "Revision: 2" in fake_client.received_prompt
    assert "Page: 2" in fake_client.received_prompt
    assert fake_client.closed is True


def test_empty_gemini_response_raises_error(monkeypatch):
    fake_client = FakeGeminiClient(None)

    monkeypatch.setattr(
        "grounded_answer.genai.Client",
        lambda **kwargs: fake_client
    )

    pages = [
        {
            "revision_no": 2,
            "page_number": 2,
            "page_text": "Apply 3 finish coats."
        }
    ]

    with pytest.raises(
        RuntimeError,
        match="Gemini returned an empty response."
    ):
        generate_grounded_answer("How many coats?", pages)

    assert fake_client.closed is True


def test_whitespace_gemini_response_raises_error(monkeypatch):
    fake_client = FakeGeminiClient("   ")

    monkeypatch.setattr(
        "grounded_answer.genai.Client",
        lambda **kwargs: fake_client
    )

    pages = [
        {
            "revision_no": 2,
            "page_number": 2,
            "page_text": "Apply 3 finish coats."
        }
    ]

    with pytest.raises(RuntimeError):
        generate_grounded_answer("How many coats?", pages)

    assert fake_client.closed is True

