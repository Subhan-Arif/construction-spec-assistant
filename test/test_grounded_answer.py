from grounded_answer import generate_grounded_answer


test_pages = [
    {
        "revision_no": 2,
        "page_number": 2,
        "page_text": "PT-01: Apply 3 finish coats to plasterboard walls."
    }
]

question = "How many layers of colored finish go on the plasterboard walls?"

answer = generate_grounded_answer(question, test_pages)

print("\nGenerated Answer:")
print(answer)