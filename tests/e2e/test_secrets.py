"""What is in secrets/ opens the systems, also when it has changed since the first start."""

from lab import Crm, compose, secret, wait_for, wp

SOMETHING_ELSE = "zovsim-inshyi-parol-27"


def opens_the_site(password: str) -> bool:
    try:
        wp("user", "check-password", "admin", password)
    except RuntimeError:
        return False
    return True


def test_admin_has_the_password_from_secrets() -> None:
    set_password = f"echo {SOMETHING_ELSE} | bin/command set-password admin"
    compose("exec", "-T", "--user", "www-data", "crm", "sh", "-c", set_password)
    wp("user", "update", "admin", f"--user_pass={SOMETHING_ELSE}", "--skip-email")
    assert not Crm().http.get("/App/user").is_success
    assert not opens_the_site(secret("site_admin_password"))

    for setup in ("crm-setup", "site-setup"):
        compose("run", "--rm", "--no-deps", setup)

    assert Crm().http.get("/App/user").is_success
    assert opens_the_site(secret("site_admin_password"))
    assert not opens_the_site(SOMETHING_ELSE)


def test_the_crm_opens_its_database_with_the_password_from_secrets() -> None:
    command = ("bin/command", "config:set", "database.password", SOMETHING_ELSE)
    compose("exec", "-T", "--user", "www-data", "crm", *command)
    compose("restart", "crm")
    wait_for(lambda: Crm().http.get("/App/user").is_success, "the CRM", seconds=90)
