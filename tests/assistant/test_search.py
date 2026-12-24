"""How good the search is with the instructions as they are, and what it takes for the same word."""

import pytest

from assistant.answers import ENOUGH
from assistant.exam import hold, place, questions
from assistant.search import Index, beginnings, parts
from instructions import all_sections, section


@pytest.mark.parametrize(
    ("part", "right", "in_the_letter", "honest"), [("tuning", 48, 57, 15), ("held_out", 10, 20, 8)]
)
def test_the_exam_does_not_get_worse(
    part: str, right: int, in_the_letter: int, honest: int
) -> None:
    """Whoever changes the search or the instructions sees here what that does to the answers."""
    result = hold(all_sections(), None, part)
    assert sum(each.is_right for each in result.known) >= right
    assert sum(each.is_in_the_letter for each in result.known) >= in_the_letter
    assert sum(each.is_right for each in result.unknown) >= honest


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("пошта поштою пошті", "пошта пошта пошта"),
        ("комп’ютер", "комп'ютера"),
        ("не приходить код в СРМ", "Код для CRM не приходить"),
        ("мій айфон", "на телефоні"),
    ],
)
def test_words_that_mean_the_same_are_the_same(one: str, other: str) -> None:
    assert sorted(beginnings(one)) == sorted(beginnings(other))


@pytest.mark.parametrize("pair", ["новий новини", "інтернет інтерес", "відповідь відпустка"])
def test_words_that_only_begin_alike_are_not(pair: str) -> None:
    one, other = beginnings(pair)
    assert one != other


def test_a_question_without_a_word_of_the_instructions_finds_nothing() -> None:
    index = Index(all_sections())
    assert index.find("") == []
    assert index.find("Доброго дня!") == []
    assert index.find("What is the weather like?") == []
    assert Index([]).find("пошта") == []


def test_the_whole_heading_is_the_best_question() -> None:
    [first, *_] = Index(all_sections()).find("Коли листа немає")
    assert first.section == section("Коли листа немає")
    assert first.score > 1


def test_what_else_a_letter_is_about_does_not_matter() -> None:
    index = Index(all_sections())
    alone = index.find("не приходить код для входу в CRM")[0]
    in_a_letter = index.find(
        "Доброго дня! Учора я повернулася з відпустки, а зранку в мене зустріч із клієнтом."
        " Не приходить код для входу в CRM. У понеділок суд, тож дуже прошу швидше!"
    )
    assert alone.section == section("Коли щось не виходить")
    assert alone in in_a_letter[:2]


@pytest.mark.parametrize(
    "letter",
    [
        "Вітаю. {}, а мені ще здавати договір. Що робити?",
        "Перепрошую, що турбую, але {}",
        "{}. У мене через годину зустріч із клієнтом, а в понеділок суд.",
        "Тарасе, допоможи, будь ласка: {}. Остап",
    ],
)
def test_a_question_in_a_whole_letter_is_answered_almost_as_often(letter: str) -> None:
    index, right, honest = Index(all_sections()), 0, 0
    for text, answers in questions("tuning"):
        best = next(iter(index.find(letter.format(text.rstrip(".!?")))), None)
        found = place(best.section) if best and best.score >= ENOUGH else ""
        right += found in answers
        honest += not answers and not found
    assert (right >= 41, honest >= 15) == (True, True), f"{right} of 63, {honest} of 18"


def test_a_line_that_only_the_mail_program_has_broken_is_one_sentence() -> None:
    begins, ends = "не приходить код для входу в CRM, хоча я чекаю на нього вже цілу", "годину."
    assert parts(f"Доброго дня\n{begins}\n{ends} Дякую") == [
        "Доброго дня",
        f"{begins} {ends}",
        "не приходить код для входу в CRM",
        "хоча я чекаю на нього вже цілу годину.",
        "Дякую",
    ]
