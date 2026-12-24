"""Writes out/recovery-sheet.txt: what somebody needs to bring everything back when this computer is
gone. It has the keys of the vault in it, so it is not shown here."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
SHEET = ROOT / "out/recovery-sheet.txt"

TEXT = """Якщо комп'ютера з системами Fictio більше немає

Цей аркуш відкриває резервні копії: справи, пошту, сайт і всі паролі. Роздрукуйте його й покладіть у
сейф або збережіть у менеджері паролів, а файл видаліть.

Де копії:         {place}
Ключ до копій:    {key}
Пароль сховища:   {password}

На новому комп'ютері з Docker, git, make і Python (версії в README):

1. git clone https://github.com/lecorrr/legal-ops-lab.git
2. cd legal-ops-lab
3. mkdir --mode 700 secrets
4. echo {key} > secrets/backup_key
5. echo {password} > secrets/vault_password
6. echo {setting} > .env
7. make restore
"""

ONLY_HERE = """So far the copies are only on this computer. They would be gone with it, and a sheet
would help nobody. How to put them on another disk or computer: docs/real-domain.md"""


def main() -> int:
    found = subprocess.run(
        ["docker", "compose", "config", "--format", "json"],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    services = json.loads(found.stdout)["services"]
    place = services["backup"]["environment"]["RESTIC_REPOSITORY"]
    setting = f"BACKUP_REPOSITORY={place}"
    if "//vault:" in place:
        [vault] = services["vault"]["volumes"]
        if vault["type"] == "volume":
            print(ONLY_HERE, file=sys.stderr)
            return 1
        place = vault["source"]
        setting = f"VAULT_DIR={place}"

    key, password = (
        (ROOT / "secrets" / name).read_text(encoding="utf-8").strip()
        for name in ("backup_key", "vault_password")
    )
    SHEET.parent.mkdir(exist_ok=True)
    SHEET.touch(mode=0o600)
    text = TEXT.format(place=place, setting=setting, key=key, password=password)
    SHEET.write_text(text, encoding="utf-8")
    print(f"It is in {SHEET.relative_to(ROOT)}. Print it, or put it into a password manager.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
