"""The news as those who write and read them see it."""

import re
import uuid
from datetime import UTC, datetime
from typing import Any

from lab import Crm, Site, run_job, wait_for
from post import body, letters_to

LIST, TEMPLATE = "Новини поштою", "Новини: зразок випуску"


def new_address() -> str:
    return f"{uuid.uuid4().hex[:12]}@klient.test"


def sign_up(site: Site, address: str) -> str:
    """Fills in the form on the website, and returns the answer."""
    form = site.open_form("/pidpyska/", "news")
    answer = site.send(form | {"email": address, "consent": "yes"})
    assert answer.status_code == 201
    message: str = answer.json()["message"]
    return message


def link_to_confirm(address: str) -> str:
    letters = wait_for(lambda: letters_to(address), "the letter with the link", seconds=40)
    return link_in_letter(letters[0], "confirmOptIn")


def link_in_letter(letter: Any, purpose: str) -> str:
    link = re.search(rf"https://[^\s)]+entryPoint={purpose}[^\s)]+", body(letter))
    assert link
    return link.group()


def press_the_button(site: Site, link: str) -> str:
    """Opens the page behind a link and presses its button. Returns what the page says then."""
    page = site.http.get(link, follow_redirects=True).text
    fields = dict(re.findall(r'name="(news\[\w+\])" value="([^"]+)"', page))
    assert fields, "there is no button on the page"
    return site.http.post("/pidpyska/", data=fields, follow_redirects=True).text


def subscribe(site: Site, address: str) -> None:
    sign_up(site, address)
    assert "Готово, ви підписані" in press_the_button(site, link_to_confirm(address))


def is_reader(crm: Crm, address: str) -> bool:
    """Whether the next issue would go to this address."""
    [news] = crm.find("TargetList", name=LIST)
    wanted = {"select": "emailAddress,targetListIsOptedOut", "maxSize": "200"}
    cards = [
        card
        for link in ("leads", "contacts")
        for card in crm.http.get(f"/TargetList/{news['id']}/{link}", params=wanted).json()["list"]
    ]
    return any(
        card["emailAddress"] == address and not card["targetListIsOptedOut"] for card in cards
    )


def send_issue(author: Crm, telegram: str = "", status: str = "Active") -> str:
    """Writes an issue in the CRM and sends it, unless its status says no. Returns its subject."""
    subject = f"Новини {uuid.uuid4().hex[:8]}"
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:00")
    [news], [template] = (
        author.find("TargetList", name=LIST),
        author.find("EmailTemplate", name=TEMPLATE),
    )
    letter = author.http.get(f"/EmailTemplate/{template['id']}").json()
    campaign = author.add(
        "Campaign",
        name=subject,
        type="Newsletter",
        status=status,
        targetListsIds=[news["id"]],
        telegramText=telegram,
        telegramSendAt=now if telegram else None,
    )
    author.add(
        "MassEmail",
        name=subject,
        campaignId=campaign,
        targetListsIds=[news["id"]],
        emailTemplateId=author.add(
            "EmailTemplate", name=subject, subject=subject, body=letter["body"], isHtml=True
        ),
        status="Pending",
        startAt=now,
    )
    run_job("ProcessMassEmail")
    return subject


def issue_for(address: str, subject: str) -> Any:
    """The letter with this issue, once it is there."""
    return wait_for(
        lambda: [letter for letter in letters_to(address) if letter["Subject"] == subject],
        f"the issue for {address}",
    )[0]
