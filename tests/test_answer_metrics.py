
from evaluation.answer_metrics import (
    check_expected_answer,
    check_abstention,
)


def test_expected_answer_match():
    answer = "3 finish coats of matte acrylic paint are required."

    assert check_expected_answer(
        answer,
        "3 finish coats"
    ) is True


def test_expected_answer_case_insensitive():
    answer = "Matte Acrylic Paint is specified."

    assert check_expected_answer(
        answer,
        "matte acrylic paint"
    ) is True


def test_expected_answer_no_match():
    answer = "One finish coat is required."

    assert check_expected_answer(
        answer,
        "3 finish coats"
    ) is False


def test_abstention_detected():
    answer = "The paint brand is not specified in the document."

    assert check_abstention(answer) is True


def test_abstention_no_mention():
    answer = "There is no mention of the paint brand."

    assert check_abstention(answer) is True


def test_abstention_not_detected():
    answer = "Three finish coats of matte acrylic paint are required."

    assert check_abstention(answer) is False
