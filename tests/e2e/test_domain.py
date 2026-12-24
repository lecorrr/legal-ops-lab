"""The firm's names: what the DNS says about them, and the certificates of the servers."""

import dns.resolver
import pytest

from lab import NETWORK, PORT, compose, look_up, wait_for
from post import certificate, serial_numbers, text_record

WEB = [
    "fictio.test",
    *(f"{name}.fictio.test" for name in ("www", "crm", "mail", "tasks", "outside")),
]
SERVERS = [
    *((name, int(PORT), False) for name in WEB),
    ("smtp.fictio.test", 25, True),
    ("smtp.fictio.test", 465, False),
    ("imap.fictio.test", 993, False),
]


def test_the_zone_leads_to_every_server() -> None:
    assert {address for name in WEB for address in look_up(name, "A")} == {f"{NETWORK}.3"}
    assert look_up("fictio.test", "MX") == ["10 smtp.fictio.test."]
    assert look_up("smtp.fictio.test", "A") == [f"{NETWORK}.4"]
    assert look_up("imap.fictio.test", "A") == [f"{NETWORK}.5"]
    # Where a mail program looks when a person types only an address.
    assert look_up("_imaps._tcp.fictio.test", "SRV") == ["0 1 993 imap.fictio.test."]
    assert look_up("_submissions._tcp.fictio.test", "SRV") == ["0 1 465 smtp.fictio.test."]


def test_the_zone_says_who_may_write_in_the_name_of_the_firm() -> None:
    assert text_record("fictio.test") == "v=spf1 mx -all"
    assert "p=reject" in text_record("_dmarc.fictio.test")
    assert {text_record(f"{name}.fictio.test") for name in ("www", "crm", "mail", "tasks")} == {
        "v=spf1 -all"
    }
    assert '0 issue "ca.fictio.test"' in look_up("fictio.test", "CAA")


PHP = "echo dns_get_record('smtp.fictio.test', DNS_A)[0]['ip'];"
NODE = "require('dns').resolve4('smtp.fictio.test', (error, [address]) => console.log(address))"


@pytest.mark.parametrize(
    ("program", "question"),
    [
        ("site", ("php", "-r", PHP)),
        ("crm", ("php", "-r", PHP)),
        ("automation", ("node", "-e", NODE)),
    ],
)
def test_a_program_that_asks_the_internet_finds_the_firm_in_its_zone(
    program: str, question: tuple[str, ...]
) -> None:
    """Otherwise no mail leaves it while the DNS of the internet does not answer."""
    assert compose("exec", "-T", program, *question).strip() == f"{NETWORK}.4"


def test_nothing_else_exists_for_the_lab() -> None:
    with pytest.raises(dns.resolver.NXDOMAIN):
        look_up("example.com", "MX")


@pytest.mark.parametrize(("name", "port", "starttls"), SERVERS)
def test_every_server_shows_a_valid_certificate(name: str, port: int, starttls: bool) -> None:
    assert certificate(name, port, starttls)["subjectAltName"] == (("DNS", name),)


@pytest.mark.last
def test_certificates_are_renewed_while_the_servers_run(first_certificates: set[str]) -> None:
    """scripts/test.sh lets them live for five minutes, so by now they are due."""
    wait_for(lambda: serial_numbers().isdisjoint(first_certificates), "the renewal", seconds=300)


# The first name belongs to another server of the firm, the second to somebody else.
@pytest.mark.parametrize("name", ["crm.fictio.test", "bank.test"])
def test_a_server_gets_no_certificate_for_a_foreign_name(name: str) -> None:
    script = f"""
        export REQUESTS_CA_BUNDLE=/run/secrets/ca.crt
        timeout 15 certbot certonly --standalone --non-interactive --agree-tos \\
            --register-unsafely-without-email --server "$CERT_DIRECTORY" --domain {name} \\
            --config-dir /tmp/foreign --work-dir /tmp/foreign --logs-dir /tmp/foreign &> /dev/null
        ls /tmp/foreign/live 2> /dev/null || echo "no certificate"
        rm -rf /tmp/foreign
    """
    assert compose("exec", "-T", "smtp", "bash", "-c", script).strip() == "no certificate"
