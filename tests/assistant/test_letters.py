"""What is a question, and how the answers look."""

from email.headerregistry import Address
from email.message import EmailMessage

import pytest

from assistant import letters
from assistant.answers import Verdict
from assistant.letters import Question, plain
from instructions import section

ASKER = Address("Соломія Дутка", "solomiia", "fictio.test")
QUESTION = Question(ASKER, "Код", "не приходить код", "<1@fictio.test>", "", is_reply=False)


def link(article: str) -> str:
    return f"https://crm/{article}"


def letter(text: str = "не приходить код", **headers: str) -> EmailMessage:
    message = EmailMessage()
    message["From"] = headers.pop("From", str(ASKER))
    message["Subject"] = headers.pop("Subject", "Код")
    message["Message-ID"] = "<1@fictio.test>"
    for name, value in headers.items():
        message[name.replace("_", "-")] = value
    message.set_content(text)
    return message


def test_a_colleague_asks() -> None:
    assert letters.read(letter()) == QUESTION


@pytest.mark.parametrize(
    "message",
    [
        letter(From="client@example.org"),
        letter(From="help@fictio.test"),
        letter(From="marta@fictio.test, ostap@fictio.test"),
        letter(Auto_Submitted="auto-replied"),
        letter(List_Id="<news.fictio.test>"),
    ],
)
def test_strangers_and_programs_get_no_answer(message: EmailMessage) -> None:
    assert letters.read(message) is None


@pytest.mark.parametrize(
    "rest",
    [
        "-- \nСоломія Дутка\nюристка",
        "> Вітаю!\n> Ось що про це є",
        "чт, 24 груд. 2026 р. о 10:15 Марта Гнатюк <marta@fictio.test> пише:\n> Так",
        "On Thu, 24 Dec 2026 at 10:15, Marta <marta@fictio.test> wrote:\n> Yes",
        "________________________________\nВід: Марта Гнатюк",
        "-----Original Message-----\nFrom: Marta",
        "Надіслано з iPhone",
    ],
)
def test_only_the_own_words_count(rest: str) -> None:
    question = letters.read(letter(f"не приходить код\n\n{rest}"))
    assert question
    assert question.text == "не приходить код"


def test_a_letter_in_html_is_read_as_well() -> None:
    message = letter()
    message.set_content(
        "<style>p { color: red }</style><p>не приходить&nbsp;код</p><div>-- <br>Соломія</div>",
        "html",
    )
    question = letters.read(message)
    assert question
    assert question.text == "не приходить код"


def test_an_answer_to_the_assistant_is_no_new_question() -> None:
    ours = letters.answer(QUESTION, Verdict(section("Коли листа немає")), link)
    reply = letters.read(letter("не допомогло", Subject="Re: Код", In_Reply_To=ours["Message-ID"]))
    assert reply
    assert (reply.is_reply, reply.subject) == (True, "Код")


def test_the_instruction_answers_in_its_own_words() -> None:
    verdict = Verdict(section("Коли листа немає"), (section("Коли лист дивний"),))
    message = letters.answer(QUESTION, verdict, link)
    text = message.get_content()
    assert (str(message["To"]), message["Subject"]) == (str(ASKER), "Re: Код")
    assert (message["In-Reply-To"], message["References"]) == ("<1@fictio.test>",) * 2
    assert message["Auto-Submitted"] == "auto-replied"
    assert "в інструкції: «Пошта: як читати й писати», «Коли листа немає».\n\n> " in text
    assert "Уся інструкція: https://crm/kbposhta" in text
    assert "- «Пошта: як читати й писати», «Коли лист дивний»: https://crm/kbposhta" in text
    assert "Просто дайте відповідь на цей лист" in text
    assert "штучним інтелектом" not in text


def test_an_answer_that_may_be_wrong_says_so() -> None:
    verdict = Verdict(section("Коли листа немає"), is_sure=False)
    text = letters.answer(QUESTION, verdict, link).get_content()
    assert "Не знаю напевно, чи це воно." in text
    assert "Ось що про це є" not in text


def test_the_words_of_a_model_stand_before_the_instruction_itself() -> None:
    verdict = Verdict(section("Коли листа немає"), words="Гляньте у «Спам».")
    text = letters.answer(QUESTION, verdict, link).get_content()
    assert text.index("Гляньте у «Спам».") < text.index("Звідки це:") < text.index("> ")
    assert "Відповідь склала програма зі штучним інтелектом, і вона може помилитися." in text


def test_what_nobody_has_written_down_goes_to_a_person() -> None:
    text = letters.answer(QUESTION, Verdict(None), link).get_content()
    assert "ваше запитання вже в адміністратора" in text
    handed_over = letters.hand_over(QUESTION, "Немає.", "it@fictio.test", "https://crm/kb")
    assert (str(handed_over["To"]), str(handed_over["Reply-To"])) == ("it@fictio.test", str(ASKER))
    assert "Соломія Дутка питає:\n\nне приходить код\n\nНемає." in handed_over.get_content()
    assert "Auto-Submitted" not in handed_over


def test_the_marks_of_the_text_are_gone() -> None:
    markdown = """### Спершу
Відкрийте **свою** пошту: `Ctrl`+`F5`.
Далі [код](https://example.org) або [Пошта](#KnowledgeBaseArticle/view/kbposhta).

1. Перше.
2. Друге.

| Що сталося | Що зробити |
|---|---|
| Код не приходить | Гляньте у «Спам» |
| Адреса | `imap.fictio.test` |

| | Сервер | Порт |
|---|---|---|
| Отримання | `imap.fictio.test` | 993 |

```
make up
make test
```"""
    assert plain(markdown).splitlines() == [
        "Спершу",
        "Відкрийте свою пошту: Ctrl+F5.",
        "Далі код (https://example.org) або «Пошта».",
        "",
        "1. Перше.",
        "2. Друге.",
        "",
        "- Код не приходить. Гляньте у «Спам»",
        "- Адреса: imap.fictio.test",
        "",
        "- Отримання. Сервер: imap.fictio.test; Порт: 993",
        "",
        "make up",
        "make test",
    ]
