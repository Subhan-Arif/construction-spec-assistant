from functools import lru_cache
from operator import itemgetter

import numpy as np
from fastembed import TextEmbedding

MODEL_NAME = "BAAI/bge-small-en-v1.5"
RESULT_LIMIT = 3


@lru_cache(maxsize=1)
def load_model() -> TextEmbedding:
    """Load the embedding model on the first search that needs it."""
    return TextEmbedding(model_name=MODEL_NAME, threads=2)


def rank_pages(question: str, pages: list[dict]) -> list[dict]:
    """Return up to three pages ranked by cosine similarity."""
    if not pages:
        return []

    pages = [
        page for page in pages
        if page.get("page_text", "").strip()
    ]

    if not pages:
        return []

    model = load_model()
    question_vector = next(model.query_embed(question))
    question_norm = np.linalg.norm(question_vector)
    page_vectors = model.passage_embed([page["page_text"] for page in pages])

    results = []
    for page, page_vector in zip(pages, page_vectors, strict=True):
        page_norm = np.linalg.norm(page_vector)

        if question_norm == 0 or page_norm == 0:
            continue

        score = np.dot(question_vector, page_vector) / (
            question_norm * page_norm
        )
        results.append({**page, "similarity_score": float(score)})

    results.sort(key=itemgetter("similarity_score"), reverse=True)
    return results[:RESULT_LIMIT]
