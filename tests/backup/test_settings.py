"""What becomes of secrets/ and .env when a copy comes back."""

from pathlib import Path

import pytest

from backup import restore
from backup.contents import within


@pytest.fixture
def lab(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The folder of this repository, and a copy that has been fetched."""
    lab, fetched = tmp_path / "lab", tmp_path / "fetched"
    lab.mkdir()
    secrets = within(fetched, lab / "secrets")
    secrets.mkdir(parents=True)
    (secrets / "backup_key").write_text("old")
    (secrets / "site_db_password").write_text("old")
    within(fetched, lab / ".env").write_text("AI_MODEL=gemma4:12b\n")
    monkeypatch.setattr(restore, "LAB", lab)
    monkeypatch.setattr(restore, "FETCHED", fetched)
    return lab


def test_the_key_that_has_just_opened_the_vault_stays(lab: Path) -> None:
    (lab / "secrets").mkdir()
    for name in ("backup_key", "site_db_password"):
        (lab / "secrets" / name).write_text("new")
    restore._bring_secrets_back()
    assert (lab / "secrets/backup_key").read_text() == "new"
    assert (lab / "secrets/site_db_password").read_text() == "old"


def test_the_settings_come_back(lab: Path) -> None:
    restore._bring_secrets_back()
    assert (lab / ".env").read_text() == "AI_MODEL=gemma4:12b\n"


def test_settings_that_are_there_are_not_replaced(lab: Path) -> None:
    (lab / ".env").write_text("VAULT_DIR=/mnt/backup\n")
    restore._bring_secrets_back()
    assert (lab / ".env").read_text() == "VAULT_DIR=/mnt/backup\n"
    assert (lab / "out/env-of-the-copy").read_text() == "AI_MODEL=gemma4:12b\n"
