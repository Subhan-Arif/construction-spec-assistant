
import numpy as np

from semantic_search import rank_pages


class FakeEmbeddingModel:
    """Provides predictable vectors without loading FastEmbed."""

    def query_embed(self, question):
        return iter([
            np.array([1.0, 0.0])
        ])

    def passage_embed(self, passages):
        vectors = [
            np.array([0.9, 0.1]),  # Relevant page
            np.array([0.0, 1.0]),  # Unrelated page
            np.array([0.8, 0.2]),  # Relevant page
            np.array([0.7, 0.3]),  # Relevant page
        ]

        return iter(vectors[:len(passages)])


def test_rank_pages_returns_most_relevant_first(monkeypatch):
    pages = [
        {"page_number": 1, "page_text": "Page about paint."},
        {"page_number": 2, "page_text": "Page about plumbing."},
        {"page_number": 3, "page_text": "Page about wall finishes."},
        {"page_number": 4, "page_text": "Page about coatings."},
    ]

    monkeypatch.setattr(
        "semantic_search.load_model",
        lambda: FakeEmbeddingModel()
    )

    results = rank_pages("Question about paint", pages)

    assert results[0]["page_number"] == 1
    assert results[0]["similarity_score"] > results[1]["similarity_score"]


def test_rank_pages_returns_maximum_three_results(monkeypatch):
    pages = [
        {"page_number": 1, "page_text": "Page one."},
        {"page_number": 2, "page_text": "Page two."},
        {"page_number": 3, "page_text": "Page three."},
        {"page_number": 4, "page_text": "Page four."},
    ]

    monkeypatch.setattr(
        "semantic_search.load_model",
        lambda: FakeEmbeddingModel()
    )

    results = rank_pages("Test question", pages)

    assert len(results) == 3


def test_rank_pages_returns_similarity_scores(monkeypatch):
    pages = [
        {"page_number": 1, "page_text": "Page one."},
        {"page_number": 2, "page_text": "Page two."},
        {"page_number": 3, "page_text": "Page three."},
        {"page_number": 4, "page_text": "Page four."},
    ]

    monkeypatch.setattr(
        "semantic_search.load_model",
        lambda: FakeEmbeddingModel()
    )

    results = rank_pages("Test question", pages)

    for page in results:
        assert isinstance(page["similarity_score"], float)
        assert -1.0 <= page["similarity_score"] <= 1.0


def test_rank_pages_returns_empty_list_for_empty_pages():
    results = rank_pages("Test question", [])

    assert results == []

def test_rank_pages_ignores_blank_pages(monkeypatch):
    pages = [
        {"page_number": 1, "page_text": "   "},
        {"page_number": 2, "page_text": "Page about paint."},
        {"page_number": 3, "page_text": ""},
    ]

    monkeypatch.setattr(
        "semantic_search.load_model",
        lambda: FakeEmbeddingModel()
    )

    results = rank_pages("Question about paint", pages)

    assert len(results) == 1
    assert results[0]["page_number"] == 2


def test_rank_pages_skips_zero_norm_embeddings(monkeypatch):

    class ZeroVectorModel:
        def query_embed(self, question):
            return iter([np.array([1.0, 0.0])])

        def passage_embed(self, passages):
            return iter([
                np.array([0.0, 0.0]),
                np.array([0.9, 0.1])
            ])

    pages = [
        {"page_number": 1, "page_text": "Zero vector page."},
        {"page_number": 2, "page_text": "Relevant paint page."}
    ]

    monkeypatch.setattr(
        "semantic_search.load_model",
        lambda: ZeroVectorModel()
    )

    results = rank_pages("Question about paint", pages)

    assert len(results) == 1
    assert results[0]["page_number"] == 2
    assert results[0]["similarity_score"] > 0
    