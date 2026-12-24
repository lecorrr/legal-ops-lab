"""The day on which everything is lost."""

import os
import subprocess
from pathlib import Path

import pytest

from lab import ROOT, Crm, Site, ask_the_crm, compose, wait_for, wp
from post import Mailbox, letter, refusal, send_as


def files(folder: Path) -> dict[str, bytes]:
    """Without the notes that are not secrets."""
    return {
        str(path.relative_to(folder)): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file() and not path.name.startswith(".")
    }


# After everything else: afterwards the lab is another one.
@pytest.mark.last
@pytest.mark.last
def test_everything_comes_back(tmp_path: Path) -> None:
    message = letter("marta@fictio.test", "solomiia@fictio.test", "Договір у вкладенні")
    # Another test has just sent as many letters as anybody may in a minute.
    wait_for(lambda: not refusal(lambda: send_as("marta", message)), "a letter", seconds=90)
    Mailbox("solomiia").received(message)
    client_id = Crm().add("Account", name="ТОВ «Останній клієнт»")
    page = wp("post", "create", "--post_type=page", "--post_status=publish", "--porcelain",
              "--post_title=Остання сторінка", "--post_name=last-page").strip()  # fmt: skip
    compose("exec", "-T", "backup", "python3", "-m", "backup", "now")

    wp("post", "delete", page, "--force")
    ask_the_crm("DROP DATABASE crm")
    compose("exec", "-T", "mailboxes", "rm", "-rf", "/srv/mail/solomiia")

    # Not into the real folder: secrets/ belongs to the lab that somebody works with.
    folder = tmp_path / "restored"
    folder.mkdir()
    done = subprocess.run(
        ["scripts/restore.sh"],
        cwd=ROOT,
        env=os.environ | {"RESTORE_LAB": str(folder)},
        input="y\n",
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]

    assert Site().page("/last-page/").headings == ["Остання сторінка"]
    assert Crm().find("Account", id=client_id)[0]["name"] == "ТОВ «Останній клієнт»"
    assert Mailbox("solomiia").with_text(str(message["Subject"]))
    assert files(folder / "secrets") == {
        name: content
        for name, content in files(ROOT / "secrets").items()
        if name not in {"backup_key", "vault_password"}
    }
    answer = letter("solomiia@fictio.test", "marta@fictio.test", "Дякую, отримала")
    send_as("solomiia", answer)
    Mailbox("marta").received(answer)
