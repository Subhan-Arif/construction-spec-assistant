def precision_at_k(retrieved_pages, relevant_pages, k):
    if k <= 0:
        raise ValueError("k must be greater than zero.")

    retrieved_top_k = retrieved_pages[:k]

    relevant_count = sum(
        1 for page in retrieved_top_k
        if page in relevant_pages
    )

    return relevant_count / k


def recall_at_k(retrieved_pages, relevant_pages, k):
    if k <= 0:
        raise ValueError("k must be greater than zero.")

    if not relevant_pages:
        return 0.0

    retrieved_top_k = retrieved_pages[:k]

    relevant_count = sum(
        1 for page in retrieved_top_k
        if page in relevant_pages
    )

    return relevant_count / len(relevant_pages)


def reciprocal_rank(retrieved_pages, relevant_pages):
    for rank, page in enumerate(retrieved_pages, start=1):
        if page in relevant_pages:
            return 1 / rank

    return 0.0

def mean_reciprocal_rank(results):
    if not results:
        return 0.0

    scores = [
        reciprocal_rank(retrieved, relevant)
        for retrieved, relevant in results
    ]

    return sum(scores) / len(scores)

# if __name__ == "__main__":
# 
#     retrieved = [2, 1, 5]
#     relevant = [1, 2]
# 
#     print(f"Precision@3: {precision_at_k(retrieved, relevant, 3):.3f}")
#     print(f"Recall@3: {recall_at_k(retrieved, relevant, 3):.3f}")
#     print(f"RR: {reciprocal_rank(retrieved, relevant):.3f}")
# 
#     evaluation_results = [
#         ([2, 1, 5], [1, 2]),
#         ([5, 2, 1], [1, 2]),
#         ([5, 6, 7], [1, 2])
#     ]
# 
#     print(f"MRR: {mean_reciprocal_rank(evaluation_results):.3f}")
