"""Tells the watch that a program is well, or what is wrong with it. The images of these programs
take this file along."""

import json
import os
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen

TIMEOUT_SECONDS = 10


def say(name: str, *, is_well: bool, words: str) -> bool:
    """Whether the watch has heard it. Work does not stop because nobody listens."""
    key = Path("/run/secrets/watch_key").read_text(encoding="utf-8").strip()
    request = Request(
        f"{os.environ['WATCH_URL']}/signs/{name}",
        json.dumps({"is_well": is_well, "words": words}).encode(),
        {"X-Watch-Key": key},
    )
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS):
            return True
    except (OSError, HTTPException) as error:
        print(f"The watch does not hear: {error}", flush=True)
        return False
