import json
from pathlib import Path


DATASET_PATH = Path(__file__).parent / "evaluation_dataset.json"


def load_evaluation_dataset():
    with DATASET_PATH.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    return dataset


def validate_dataset(dataset):
    required_fields = {
        "id",
        "project_key",
        "document_code",
        "revision_no",
        "question",
        "expected_answer",
        "relevant_pages",
        "answerable"
    }

    if not isinstance(dataset, list):
        raise ValueError("Evaluation dataset must be a list.")

    seen_ids = set()

    for item in dataset:
        if not isinstance(item, dict):
            raise ValueError("Each evaluation example must be an object.")

        missing_fields = required_fields - item.keys()

        if missing_fields:
            raise ValueError(
                f"Missing fields: {missing_fields}"
            )

        if not isinstance(item["id"], int):
            raise ValueError("Evaluation ID must be an integer.")
        
        if item["id"] in seen_ids:
            raise ValueError(f"Duplicate evaluation ID: {item['id']}")

        seen_ids.add(item["id"])
        
        


        for field in ["project_key", "document_code", "question", "expected_answer"]:
            if not isinstance(item[field], str) or not item[field].strip():
                raise ValueError(f"{field} must be a non-empty string.")

        if not isinstance(item["revision_no"], int):
            raise ValueError("revision_no must be an integer.")

        if not isinstance(item["answerable"], bool):
            raise ValueError("answerable must be a boolean.")        

        if not isinstance(item["relevant_pages"], list):
            raise ValueError("relevant_pages must be a list.")

        if not all(
            isinstance(page, int) and page > 0
            for page in item["relevant_pages"]
        ):
            raise ValueError("Page numbers must be positive integers.")

    return True


if __name__ == "__main__":
    dataset = load_evaluation_dataset()
    validate_dataset(dataset)

    print("Evaluation dataset loaded successfully.")
    print(f"Total evaluation examples: {len(dataset)}")