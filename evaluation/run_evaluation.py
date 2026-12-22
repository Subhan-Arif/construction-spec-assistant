from evaluation.evaluate import load_evaluation_dataset, validate_dataset
from evaluation.evaluation_queries import EVALUATION_PAGES_SQL
from evaluation.retrieval_metrics import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)

from main import connect_database
from semantic_search import rank_pages

from evaluation.answer_metrics import (
    check_expected_answer,
    check_abstention,
)

from grounded_answer import generate_grounded_answer

import json
from pathlib import Path
from datetime import datetime, timezone


def retrieve_evaluation_pages(item):
    with connect_database() as connection:
        pages = connection.execute(
            EVALUATION_PAGES_SQL,
            (
                item["project_key"],
                item["document_code"],
                item["revision_no"],
            ),
        ).fetchall()

    return pages

def evaluate_retrieval(item):

    pages = retrieve_evaluation_pages(item)

    ranked_pages = rank_pages(
        item["question"],
        pages
    )

    retrieved_page_numbers = [
        page["page_number"]
        for page in ranked_pages
    ]

    relevant_pages = item["relevant_pages"]

    if not item["answerable"]:
        return {
            "ranked_pages": ranked_pages,
            "retrieved_pages": retrieved_page_numbers,
            "relevant_pages": relevant_pages,
            "precision_at_3": None,
            "recall_at_3": None,
            "reciprocal_rank": None
        }

    return {
        "ranked_pages": ranked_pages,
        "retrieved_pages": retrieved_page_numbers,
        "relevant_pages": relevant_pages,
        "precision_at_3": precision_at_k(
            retrieved_page_numbers,
            relevant_pages,
            3
        ),
        "recall_at_3": recall_at_k(
            retrieved_page_numbers,
            relevant_pages,
            3
        ),
        "reciprocal_rank": reciprocal_rank(
            retrieved_page_numbers,
            relevant_pages
        )
    }

def evaluate_answer(item, ranked_pages):

    generated_answer = generate_grounded_answer(
        item["question"],
        ranked_pages
    )

    if item["answerable"]:
        expected_match = check_expected_answer(
            generated_answer,
            item["expected_answer"]
        )

        abstained = False

    else:
        expected_match = None
        abstained = check_abstention(generated_answer)

    return {
        "generated_answer": generated_answer,
        "expected_match": expected_match,
        "abstained": abstained
    }


def save_evaluation_report(results):
    report = {
        "evaluation_date": datetime.now(timezone.utc).isoformat(),
        "total_questions": len(results),
        "results": results
    }

    report_path = Path(__file__).parent / "evaluation_report.json"

    with report_path.open("w", encoding="utf-8") as file:
        json.dump(report, file, indent=4, ensure_ascii=False)

    print(f"\nEvaluation report saved to: {report_path}")
    
def main():
    dataset = load_evaluation_dataset()
    validate_dataset(dataset)

#     dataset = load_evaluation_dataset()
#     validate_dataset(dataset)
# 
#     dataset = dataset[:1]

    print(f"Evaluation examples: {len(dataset)}")
    print("-" * 50)

    all_results = []
    report_results = []

    for item in dataset:
        result = evaluate_retrieval(item)
        all_results.append(result)

        answer_result = evaluate_answer(
            item,
            result["ranked_pages"]
        )
        combined_result = {
            "question_id": item["id"],
            "question": item["question"],
            "expected_answer": item["expected_answer"],
            "answerable": item["answerable"],
            "retrieved_pages": result["retrieved_pages"],
            "generated_answer": answer_result["generated_answer"],
            "expected_match": answer_result["expected_match"],
            "abstained": answer_result["abstained"],
            "precision_at_3": result["precision_at_3"],
            "recall_at_3": result["recall_at_3"],
            "reciprocal_rank": result["reciprocal_rank"],
            "manual_review": "pending"
        }

        report_results.append(combined_result)

        print(f"\nQuestion {item['id']}: {item['question']}")
        print(f"Retrieved pages: {result['retrieved_pages']}")
        print(f"Generated answer: {answer_result['generated_answer']}")

        if item["answerable"]:
            print(f"Expected answer: {item['expected_answer']}")
            print(f"Expected answer match: {answer_result['expected_match']}")

            print(f"Precision@3: {result['precision_at_3']:.3f}")
            print(f"Recall@3: {result['recall_at_3']:.3f}")
            print(f"Reciprocal Rank: {result['reciprocal_rank']:.3f}")

        else:
            print(f"Expected answer: {item['expected_answer']}")
            print(f"Abstention detected: {answer_result['abstained']}")

    answerable_results = [
        result for result in all_results
        if result["precision_at_3"] is not None
    ]
    
    unanswerable_results = [
    result for result in all_results
    if result["precision_at_3"] is None
    ]

    average_precision = sum(
        result["precision_at_3"] for result in answerable_results
    ) / len(answerable_results)

    average_recall = sum(
        result["recall_at_3"] for result in answerable_results
    ) / len(answerable_results)

    overall_mrr = sum(
        result["reciprocal_rank"] for result in answerable_results
    ) / len(answerable_results)

    print("\n" + "=" * 50)
    print("OVERALL RETRIEVAL EVALUATION")
    print("=" * 50)
    print(f"Evaluated questions: {len(answerable_results)}")
    print(f"Skipped questions: {len(all_results) - len(answerable_results)}")
    print(f"Average Precision@3: {average_precision:.3f}")
    print(f"Average Recall@3: {average_recall:.3f}")
    print(f"Mean Reciprocal Rank: {overall_mrr:.3f}")
 


    print("\nUNANSWERABLE QUESTIONS")
    print("=" * 50)
    print(f"Questions evaluated: {len(unanswerable_results)}")
    save_evaluation_report(report_results)


if __name__ == "__main__":
    main()

