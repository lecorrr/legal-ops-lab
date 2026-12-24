# legal-ops-lab

[![CI](https://github.com/lecorrr/legal-ops-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/lecorrr/legal-ops-lab/actions/workflows/ci.yml)

The IT of a small remote law firm, on one computer. The firm is called Fictio. It is
invented, and so are its lawyers, clients and matters; what runs around them is real.

Version 0.5.0 has the firm's website, its CRM, its domain with DNS, certificates and mail, the
accounts of its staff, the automation around them, and the board where the work on the website is
done. The [roadmap](#roadmap) lists the part still to come.

![The home page of the site](docs/images/site.png)

## What it does

**The website** is WordPress in Ukrainian, with an English version of every page under `/en/`.
An editor adds a page, picks the request form from the list of blocks and pairs the page with
its translation. The site's own code adds what search engines read (descriptions, language
pairs, structured data) and gives Ukrainian titles an address in Latin letters. Visitors get no
cookies and nothing that loads from another server. The only plugin from outside is the one that
asks editors for a second step at sign-in.

**A request** does not depend on the CRM being up. The site stores it encrypted, thanks the
visitor and hands it to the CRM, at once or, when the CRM is down, as soon as it is back. If
that takes longer than 15 minutes, the administrator gets a mail.

**The CRM** is EspoCRM with a module of its own. It checks every inquiry for a conflict of
interest, whether the names are written in Ukrainian or in Latin letters. It recognises a person
who has written before, picks a lawyer by practice and sets the time to answer in working hours.
When the other side is a client of the firm, no lawyer sees the inquiry until the intake manager
has looked at it.

![An inquiry against a client of the firm is held back for a check](docs/images/crm-conflict.png)

**The domain** is a zone file in this repository. A name server answers from it, and the mail
server, the certificate authority and the tests rely on those answers. Every server gets its own
certificate the way it would from Let's Encrypt, and renews it while it runs.

**The mail** goes through Postfix, Dovecot and Rspamd. What leaves is signed (DKIM), what
arrives is checked (SPF, DKIM, DMARC), and whoever writes in the name of a colleague or a client
from a foreign server is refused with a reason. People read their mail in the browser or in any
mail program. The website and the CRM send with accounts of their own.

![The office's mailbox in the browser, with a letter from a client](docs/images/mail.png)

**The staff** is one file. Whoever is in [`staff/people.toml`](staff/people.toml) has a mailbox, and
in the CRM and on the website what the role opens. `make staff` compares the list with the real
accounts, shows the difference, asks and does it:

```
Остап Вербовий (ostap)
  ~ mail     addresses +yurii
  ~ CRM      practices +companies-abroad
Юрій Кравець (yurii), gone since 2027-01-15
  - mail     close, ostap gets the mailbox
  - CRM      close, ostap gets the open work
Назар Коваль (nazar)
  + mail     nazar@
  + CRM      Lawyer

Do this? [y/N]
```

A new colleague finds the invitations in the new mailbox. When somebody leaves, every account and
every open session ends at once, and a colleague has the mail, the open matters and the new
requests. `make access` shows who can open what, and which accounts nobody put on the list.

**The automation** is six flows in n8n, kept in this repository like the rest of the code. The office
reads about a new request in Telegram, and once more when nobody has answered it in time: the number,
the practice, the deadline and a link, but not whose request it is. n8n has a key that cannot find out
either. Another service can be told as well; there is a [guide](docs/uk/make-i-zapier.md) for the same
flow in Make and Zapier. When a flow fails, the administrator gets a mail.

![The flow behind the bot: who wants the news, who has had enough, and what happens then](docs/images/flow.png)

**The news** goes out once a month, by mail and in Telegram, to those who asked for it. An address counts
when its owner has pressed the button in a letter. Leaving takes one press as well: in the letter, in
the mail program itself, or under the message of the bot. It works while the CRM is down. What people
write to the bot is kept nowhere, because a chat is no place for the story of a client.

<img src="docs/images/telegram.png" alt="A reader agrees, gets an issue and can leave with one button" width="320">

**The work on the website** is on one board, in Vikunja: what the office, the SEO specialist and the
developer from outside want from each other, and what a program finds. Every night it opens all pages as
a visitor does and looks for [typical mistakes](tasks/audit/rules.toml): links that lead nowhere, pages
without a description or a Ukrainian version, heavy images, files from servers of strangers, promises
that the rules of ethics forbid advocates to make. Each kind of mistake is one card for the team that
can repair it, with the pages, the reason, what to do and a date. Whoever moves a card to "На перевірці"
hears from the same program a minute later whether it is done, or what is still missing.

![The board: cards of people and of the audit](docs/images/board.png)

**A brief is a table.** The SEO specialist attaches it to a card: which page gets which title,
description or heading, and which old address leads to which new one. The program reads it, says what to
look at again, and compares the site with it line by line when somebody says that it is done. On Monday
the office reads in Telegram what was done, what is open and what is late.

![A card with a brief, and what the audit says about it](docs/images/brief.png)

**Access** is as narrow as the job. The website can add inquiries to the CRM and do nothing
else there, so a break-in on the site does not open the clients' files. Lawyers see their own
inquiries, leads and matters. The developer from outside has the board and nothing else, because the
code comes as a pull request. A password alone opens neither the CRM nor the website, and a stolen one
for the mail does not let anybody write as somebody else.

## Quick start

Needs Docker 25 or newer with the Compose plugin (2.24 or newer), `make`, `openssl` and Python 3.12
or newer.

```bash
make up
```

This builds and starts everything, opens the accounts of the invented staff, and prints the addresses
and which file in `secrets/` has which password. The names end in `.test`, which no DNS server on the
internet knows, so tell your computer:

```bash
echo "127.0.0.1 fictio.test www.fictio.test crm.fictio.test tasks.fictio.test mail.fictio.test outside.fictio.test" | sudo tee -a /etc/hosts
```

The certificates come from an authority that `make up` creates for this lab and that is only
valid for names under `fictio.test`. To open the lab in Chrome without a warning:

```bash
certutil -d sql:$HOME/.pki/nssdb -A -t "C,," -n legal-ops-lab -i secrets/ca.crt
```

Clients and matters to look at, a client's letter in the office's mailbox, and an issue of the news
that waits to be sent:

```bash
make demo
```

Ten things to try:

1. Send a request from the trademarks page. It is in the CRM a second later, and the lawyer
   `ostap` has a mail about it within a minute.
2. Send another one and name `Vyhadanyi Lys LLC` as the other side. The firm works for
   ТОВ «Вигаданий Лис», so the inquiry goes to the intake manager and not to a lawyer.
3. Stop the CRM with `docker compose stop crm`, send a request, and start it again with
   `docker compose start crm`. The request arrives on its own.
4. Answer the client's letter as `marta` at `https://mail.fictio.test:7443`. What the client gets
   is at `https://outside.fictio.test:7443`, with the firm's signature among the headers.
5. Run `make forge`. It writes to Ostap in Marta's name and asks for a transfer to a new account.
   The mail server refuses it.
6. Hire somebody: a new section at the end of `staff/people.toml`, then `make staff`. Open the new
   mailbox and follow the invitation to the CRM. Then let them go with `leaves` and `successor`, and
   look what is left of the open windows.
7. Subscribe to the news at `https://www.fictio.test:7443/pidpyska/`, with any address you like, and in
   Telegram, where you play the reader at `https://outside.fictio.test:7443/telegram/`. Then sign in to
   the CRM as `marta` and send the issue that `make demo` has prepared ([how](docs/uk/novyny.md)).
8. Open the flows at `http://localhost:7678`, as `it@fictio.test` with the password in
   `secrets/automation_password`. The group of the office is in Telegram too, under "Fictio: звернення".
9. Run `make mistakes`, which puts a page full of mistakes on the site, and then `make audit`. The board
   is at `https://tasks.fictio.test:7443`. Olena from the SEO team signs in as `olena@seo.example`, and
   the letter with which she chooses a password is at `https://outside.fictio.test:7443`. Repair
   something on the page, as `admin` or as Olena, who may edit the site too. Move its card to
   "На перевірці", and see what comes back.
10. Write a card of your own and attach [docs/uk/tz-zrazok.csv](docs/uk/tz-zrazok.csv) to it. A minute
    later the card has a list of pages and a comment.

A mail program on this computer needs two more names, and the settings from
[docs/uk/poshta.md](docs/uk/poshta.md):

```bash
printf "10.213.7.4 smtp.fictio.test\n10.213.7.5 imap.fictio.test\n" | sudo tee -a /etc/hosts
```

`make down` stops the lab and keeps its data; until then it comes back by itself after a restart
or a power cut. It uses about 1.5 GB of memory, a third of it for n8n. Ports 7443, 7080 and 7678 are
open on this computer only. The containers use the network 10.213.7.0/26, and so does this computer to
reach the mail server and the name server. To change them, put `HTTPS_PORT`, `HTTP_PORT`,
`AUTOMATION_PORT` and `NETWORK` (the first three numbers, `10.213.7`) in a file called `.env`.

## Checks

```bash
make check     # style, static analysis (PHPStan level 8, strict mypy) and unit tests
make browser   # once: the browser for the end-to-end tests
make test      # starts a second, empty lab, tests it from outside and removes it
```

The end-to-end tests use the lab as a visitor, an editor, a lawyer, a client, a reader, a contractor,
the website and an intruder do: they send the form with and without its script, stop the CRM in the
middle, forge mail, guess passwords, try the keys of the programs on everything they should not open,
let a colleague come and leave, let readers subscribe, block the bot and change their minds, and say
that a card is done when it is not. They also open the site on a slow phone and measure how long it
takes. All of it takes a quarter of an hour and needs 3 GB of free memory and
[uv](https://docs.astral.sh/uv/). `E2E_BROWSER=/usr/bin/google-chrome make test` uses the Chrome you
have instead of the downloaded one. The pipeline runs `make check` and `make test` too.

## Where things are

```
site/       the website: image, theme, the request form plugin, languages and SEO, the pages
crm/        the CRM: image and the Legal module
automation/ n8n: its flows, and the program that puts them in place
telegram/   a stand-in for Telegram, and the program that asks Telegram for messages
dns/        the zones, and the name server that answers from them
mail/       the mail server: Postfix, Dovecot, Rspamd
staff/      the list of people, and the program that opens and closes their accounts
tasks/      the board, and the audit that looks at the site and writes cards
webmail/    the settings of Roundcube
ca/         the certificate authority
edge/       Caddy, the way in to everything that has a name
db/         one database and one account per application
scripts/    what the Makefile calls
tests/      unit tests (php, staff, automation, tasks) and end-to-end tests (e2e)
docs/       runbooks, and guides for the staff (in Ukrainian)
```

- [ARCHITECTURE.md](ARCHITECTURE.md): the parts, the decisions and the threat model
- [docs/runbook.md](docs/runbook.md): what to do when requests do not reach the CRM, when mail
  does not arrive, when Telegram or the audit is silent, when a certificate runs out, and when somebody
  joins, leaves or loses a laptop
- [docs/real-domain.md](docs/real-domain.md): what changes with a real domain, a mail server on
  the internet or Google Workspace, and a real bot
- [docs/uk/pershyi-den.md](docs/uk/pershyi-den.md): the first day of a new colleague
- [docs/uk/redaktoru.md](docs/uk/redaktoru.md): how to add a page, a form or an article
- [docs/uk/zavdannia.md](docs/uk/zavdannia.md): the board, for the developer, the SEO specialist and the
  office: how to write a task, how to write a brief, and when it counts as done
- [docs/uk/poshta.md](docs/uk/poshta.md): how to read and write mail, in the browser and elsewhere
- [docs/uk/novyny.md](docs/uk/novyny.md): how to send an issue of the news
- [docs/uk/make-i-zapier.md](docs/uk/make-i-zapier.md): n8n, Make or Zapier, and the same flow in each
- [docs/uk/kompiuter.md](docs/uk/kompiuter.md): which computer to buy, and how to set it up

## Roadmap

0.6, uptime and AI: alerts, restores on a timer, and an assistant that answers staff from the firm's own
instructions.

## Not for production as it is

This is a lab on one computer. Mail for anybody outside the firm goes to Mailpit and not to
people, a page in the browser stands in for Telegram, the certificate authority is its own, and there
are no backups yet (0.6). The site says on every page that the firm is invented.

The code is under the [MIT License](LICENSE). The fonts have their own licenses, next to them
in `site/themes/fictio/assets/fonts`.
