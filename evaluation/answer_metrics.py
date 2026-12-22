
def check_expected_answer(generated_answer, expected_answer):
    """
    Basic text comparison for evaluation.
    This is a simple indicator, not a complete correctness metric.
    """
    generated = generated_answer.lower()
    expected = expected_answer.lower()

    return expected in generated


def check_abstention(generated_answer):
    abstention_phrases = [
        "not specified",
        "not provided",
        "not mentioned",
        "does not specify",
        "does not contain",
        "could not find",
        "not contain",
        "insufficient information",
        "no mention",
        "there is no",
        "not available"
    ]

    generated = generated_answer.lower()

    return any(
        phrase in generated
        for phrase in abstention_phrases
    )


