"""What restic says when something is wrong."""

import json

import pytest

from backup.restic import complaint

WRONG_KEY = {"message_type": "exit_error", "code": 12, "message": "Fatal: wrong password"}
NOT_READ = {
    "message_type": "error",
    "error": {"message": "open /data/x: no such file"},
    "item": "/data/x",
}
WITH_PLACES = {
    "message_type": "exit_error",
    "code": 1,
    "message": "no snapshot\nmain.run\n\t/main.go:1",
}


@pytest.mark.parametrize(
    ("said", "words"),
    [
        (json.dumps(WRONG_KEY), "Fatal: wrong password"),
        (json.dumps(NOT_READ), "open /data/x: no such file"),
        (json.dumps(WITH_PLACES), "no snapshot"),
        ("a warning\nFatal: the vault does not answer\n", "Fatal: the vault does not answer"),
        ("", ""),
    ],
)
def test_only_the_reason_is_told(said: str, words: str) -> None:
    assert complaint(said) == words
