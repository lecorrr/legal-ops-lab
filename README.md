# legal-ops-lab

The IT of a small remote law firm, on one computer. The firm is called Fictio. It is
invented, and so are its lawyers, clients and matters; what runs around them is real.

Version 0.1.2 has the first two parts: the firm's website, its CRM, and the way a request
takes from one to the other. The [roadmap](#roadmap) lists the parts still to come.

![The home page of the site](docs/images/site.png)

## What it does

**The website** is WordPress in Ukrainian, with an English version of every page under `/en/`.
An editor adds a page, picks the request form from the list of blocks and pairs the page with
its translation. The site's own code adds what search engines read (descriptions, language
pairs, structured data) and gives Ukrainian titles an address in Latin letters. There are no
third-party plugins, no cookies for visitors and nothing that loads from another server.

**A request** does not depend on the CRM being up. The site stores it encrypted, thanks the
visitor and hands it to the CRM, at once or, when the CRM is down, as soon as it is back. If
that takes longer than 15 minutes, the administrator gets a mail.

**The CRM** is EspoCRM with a module of its own. It checks every inquiry for a conflict of
interest, whether the names are written in Ukrainian or in Latin letters. It recognises a person who has
written before, picks a lawyer by practice and sets the time to answer in working hours. When
the other side is a client of the firm, no lawyer sees the inquiry until the intake manager
has looked at it.

**Access** is as narrow as the job. The website can add inquiries to the CRM and do nothing
else there, so a break-in on the site does not open the clients' files. Lawyers see their own
inquiries, leads and matters.

![An inquiry against a client of the firm is held back for a check](docs/images/crm-conflict.png)

## Quick start

Needs Docker with the Compose plugin (2.24 or newer), `make` and `openssl`.

```bash
make up
```

This builds and starts everything, then prints the addresses and which file in `secrets/` has
which password. The names end in `.test`, which no DNS server knows, so tell your computer:

```bash
echo "127.0.0.1 fictio.test www.fictio.test crm.fictio.test mail.fictio.test" | sudo tee -a /etc/hosts
```

The certificates come from an authority that `make up` creates for this lab and that is only
valid for names under `fictio.test`. To open the lab in Chrome without a warning:

```bash
certutil -d sql:$HOME/.pki/nssdb -A -t "C,," -n legal-ops-lab -i secrets/ca.crt
```

Staff, clients and matters to look at:

```bash
make demo
```

Three things to try:

1. Send a request from the trademarks page. It is in the CRM a second later, and the lawyer's
   mail arrives in Mailpit within a minute.
2. Send another one and name `Vyhadanyi Lys LLC` as the other side. The firm works for
   ТОВ «Вигаданий Лис», so the inquiry goes to the intake manager and not to a lawyer.
3. Stop the CRM with `docker compose stop crm`, send a request, and start it again with
   `docker compose start crm`. The request arrives on its own.

`make down` stops the lab and keeps its data; until then it comes back by itself after a restart
or a power cut. It uses less than 1 GB of memory. Ports 7443 and 7080 are open on this computer
only, and the containers use the network 10.213.7.0/26. To change them, run `make down` and put
`HTTPS_PORT`, `HTTP_PORT` and `SUBNET` in a file called `.env`.

## Checks

```bash
make check     # style, static analysis (PHPStan level 8, strict mypy) and unit tests
make browser   # once: the browser for the end-to-end tests
make test      # starts a second, empty lab, tests it from outside and removes it
```

The end-to-end tests use the lab as a visitor, an editor, a lawyer, the website and an
intruder do: they send the form with and without its script, stop the CRM in the middle,
guess passwords and try the website's key on everything it should not open. The tests need
[uv](https://docs.astral.sh/uv/). `E2E_BROWSER=/usr/bin/google-chrome make test` uses the Chrome
you have instead of the downloaded one. The pipeline runs `make check` and `make test` too.

## Where things are

```
site/       the website: image, theme, the request form plugin, languages and SEO, the pages
crm/        the CRM: image and the Legal module
edge/       Caddy, which has the certificates and the only open ports
db/         one database and one account per application
scripts/    what the Makefile calls
tests/      unit tests (php) and end-to-end tests (e2e)
docs/       runbook, and a guide for the people who edit the site (in Ukrainian)
```

- [ARCHITECTURE.md](ARCHITECTURE.md): the parts, the decisions and the threat model
- [docs/runbook.md](docs/runbook.md): what to do when requests do not reach the CRM
- [docs/uk/redaktoru.md](docs/uk/redaktoru.md): how to add a page, a form or an article

## Roadmap

- 0.2, domain and mail: DNS zones as code, certificates that renew themselves, a mail server
  with SPF, DKIM and DMARC
- 0.3, staff access: one staff file that gives and takes away accounts in every system
- 0.4, automation: the same flow in n8n, Zapier and Make; mailings by email and Telegram with
  consent and a way out
- 0.5, SEO and contractors: an audit that opens tasks for the developer and the SEO team and
  checks that they were done
- 0.6, uptime and AI: alerts, restores on a timer, and an assistant that answers staff from
  the firm's own instructions

## Not for production as it is

This is a lab on one computer. Its mail goes to Mailpit and not to people, the certificates
are its own, and there are no backups yet (0.6). The site says on every page that the firm is
invented.

The code is under the [MIT License](LICENSE). The fonts have their own licenses, next to them
in `site/themes/fictio/assets/fonts`.
