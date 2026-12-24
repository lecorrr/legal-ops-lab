"""A colleague writes to help@, and gets the firm's instruction or a person."""

import json
import re
import uuid
from collections.abc import Iterator
from email.message import EmailMessage

import httpx
import pytest

from lab import CRM, Crm, client, compose, secret, wait_for
from post import Mailbox, body, letter, refusal, send_as, send_from_a_stranger

HELP = "help@fictio.test"

# It looks every ten seconds.
A_WHILE = 60


def ask(account: str, text: str) -> EmailMessage:
    question = letter(f"{account}@fictio.test", HELP, text)
    question.replace_header("Subject", f"Запитання {uuid.uuid4().hex[:12]}")
    send_as(account, question)
    return question


def answers_to(question: EmailMessage, account: str) -> list[EmailMessage]:
    return [
        message
        for message in Mailbox(account).messages()
        if message["In-Reply-To"] == question["Message-ID"]
    ]


def answer_to(question: EmailMessage, account: str) -> EmailMessage:
    return wait_for(lambda: answers_to(question, account), "the answer", seconds=A_WHILE)[0]


def handed_over(question: EmailMessage) -> EmailMessage:
    """The letter that the administrator gets about it."""
    number = str(question["Subject"]).split()[-1]
    return wait_for(
        lambda: Mailbox("taras").with_text(number), "the letter to a person", seconds=A_WHILE
    )[0]


def words(message: EmailMessage) -> str:
    return " ".join(body(message).replace(">", " ").split())


@pytest.fixture
def article() -> Iterator[str]:
    """An instruction of the test, which only it knows."""
    crm = Crm()
    id_ = crm.add(
        "KnowledgeBaseArticle",
        name="Кавомашина",
        status="Published",
        # As the editor of the CRM writes it.
        isHtml=True,
        body="<h2>Помити кавомашину</h2><p>Ситечко миють <b>щоп’ятниці</b>, пароль: латте.</p>",
    )
    yield id_
    crm.http.delete(f"/KnowledgeBaseArticle/{id_}").raise_for_status()


def test_a_colleague_gets_the_instruction() -> None:
    question = ask("solomiia", "Доброго дня! Не приходить код для входу в CRM, що робити?")
    answer = answer_to(question, "solomiia")
    [sender] = answer["From"].addresses
    assert (sender.display_name, sender.addr_spec) == ("Fictio, помічник", HELP)
    assert answer["Auto-Submitted"] == "auto-replied"
    assert answer["References"] == question["Message-ID"]
    assert "«Перший день: як увійти всюди», «Коли щось не виходить»" in words(answer)
    assert "- Код не приходить. Гляньте в «Спам» і зачекайте хвилину." in words(answer)
    assert f"{CRM}/#KnowledgeBaseArticle/view/kbpershyiden" in words(answer)


def test_whoever_was_not_helped_reaches_a_person() -> None:
    question = ask("solomiia", "не друкує принтер")
    answer = answer_to(question, "solomiia")
    reply = letter("solomiia@fictio.test", HELP, "Папір є, а він усе одно не друкує.")
    reply.replace_header("Subject", str(answer["Subject"]))
    reply["In-Reply-To"] = answer["Message-ID"]
    send_as("solomiia", reply)
    letter_ = handed_over(question)
    assert "Папір є, а він усе одно не друкує." in words(letter_)
    assert str(letter_["Reply-To"]) == "solomiia@fictio.test"


def test_what_nobody_has_written_down_goes_to_a_person() -> None:
    question = ask("ostap", "Коли зарплата?")
    assert "ваше запитання вже в адміністратора" in words(answer_to(question, "ostap"))
    assert "Коли зарплата? В інструкціях відповіді немає." in words(handed_over(question))


def test_strangers_cannot_ask() -> None:
    question = letter("client@klient.test", HELP, "який пароль від вашого вайфаю")
    refused = refusal(lambda: send_from_a_stranger(question, "client@klient.test"))
    assert "Only colleagues can ask here" in refused


def test_two_programs_do_not_answer_each_other() -> None:
    """Somebody on holiday lets their mail program answer."""
    away = letter("marta@fictio.test", HELP, "Я у відпустці, не приходить код")
    away["Auto-Submitted"] = "auto-replied"
    send_as("marta", away)
    # The next question comes later and has its answer, so that one has been read as well.
    answer_to(ask("marta", "не приходить код"), "marta")
    assert not answers_to(away, "marta")


def test_an_article_answers_from_the_moment_it_is_written(article: str) -> None:
    question = ask("ostap", "хто миє кавомашину?")
    answer = words(answer_to(question, "ostap"))
    assert "Ситечко миють щоп’ятниці" in answer
    assert f"{CRM}/#KnowledgeBaseArticle/view/{article}" in answer


def test_a_draft_is_nobodys_business(article: str) -> None:
    Crm().http.put(f"/KnowledgeBaseArticle/{article}", json={"status": "Draft"}).raise_for_status()
    question = ask("ostap", "хто миє кавомашину?")
    assert "латте" not in words(answer_to(question, "ostap"))


def test_what_somebody_has_changed_in_the_crm_stays() -> None:
    crm = Crm()
    before = crm.http.get("/KnowledgeBaseArticle/kbkompiuter").json()["body"]
    changed = {"body": f"{before}\n\nНоутбуки лежать у синій шафі."}
    crm.http.put("/KnowledgeBaseArticle/kbkompiuter", json=changed).raise_for_status()
    compose("run", "--rm", "--no-deps", "crm-setup")
    assert crm.http.get("/KnowledgeBaseArticle/kbkompiuter").json()["body"] == changed["body"]


def test_everybody_reads_the_instructions_and_the_office_writes_them() -> None:
    def may_write(who: str) -> bool:
        change = {"description": "Перевірено."}
        answer = Crm(who).http.put("/KnowledgeBaseArticle/kbnovyny", json=change)
        return answer.is_success

    assert Crm("ostap").find("KnowledgeBaseArticle", id="kbnovyny")
    assert not may_write("ostap")
    assert may_write("marta")


def test_the_key_of_the_assistant_opens_nothing_else() -> None:
    key = {"X-Api-Key": secret("assistant_api_key")}
    http = client(f"{CRM}/api/v1")

    def status(method: str, path: str) -> int:
        return http.request(method, path, headers=key, json={}).status_code

    assert status("GET", "/KnowledgeBaseArticle?primaryFilter=published") == httpx.codes.OK
    for path in ("/Inquiry", "/Matter", "/User", "/KnowledgeBaseArticle/kbposhta"):
        assert status("GET", path) == httpx.codes.FORBIDDEN
    assert status("PUT", "/KnowledgeBaseArticle/kbposhta") == httpx.codes.FORBIDDEN


def test_the_exam_is_the_same_with_the_articles_in_the_crm() -> None:
    log = compose("exec", "-T", "assistant", "python3", "-m", "assistant", "exam", "tuning")
    [right] = re.findall(r"^the right section +(\d+) of 63", log, re.MULTILINE)
    # Other tests change an article.
    assert int(right) >= 44


def test_nobody_reads_the_questions_in_the_log() -> None:
    question = ask("ostap", "Не друкує принтер. А в понеділок суд у справі Коваленка!")
    answer_to(question, "ostap")
    log = compose("logs", "assistant")
    assert "kbkolynepratsiuie, 2. Що спробувати (search alone, 0.0 s)" in log
    assert "Коваленка" not in log
    assert json.dumps("Коваленка")[1:-1] not in log
