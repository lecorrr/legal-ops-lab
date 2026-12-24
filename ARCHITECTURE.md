# Architecture

## The parts

| Service | Owns | Talks to |
|---|---|---|
| `edge` (Caddy) | HTTPS for all names, and the only published ports besides the editor of n8n (all of them on loopback) | `site`, `crm`, `webmail`, `tasks`, `watch`, `outside`, `telegram`, `ca` |
| `site` (WordPress on Apache) | pages, forms, requests that wait for the CRM | `db`, `smtp`, the CRM through `edge` |
| `site-cron` (same image) | everything WordPress does on a timer, every minute | the same as `site` |
| `crm` (EspoCRM on Apache) | inquiries, clients, matters, readers of the news, who may see what | `db`, `smtp` |
| `crm-daemon` (same image) | EspoCRM's jobs: mail, the news by mail, reports of new inquiries | `db`, `smtp`, `automation` |
| `automation` (n8n) | the flows between the systems, and the keys they use | the CRM through `edge`, `telegram`, `smtp` |
| `telegram-updates` | asks Telegram what people have written, and hands on the commands | `telegram`, `automation` |
| `tasks` (Vikunja) | the board for the work on the website, and who is on which team | `db`, `smtp` |
| `audit` (same image) | looks at the site, writes cards, checks what people say is done | the site through `edge`, `tasks`, `automation` |
| `db` (MariaDB) | three databases, `site`, `crm` and `tasks`, each with its own account | |
| `dns` (NSD) | the firm's zone, and that of an invented client | |
| `resolver` (dnsmasq) | whom to ask about a name, for the programs that need the internet | `dns`, the DNS of the internet |
| `ca` (Caddy) | the authority that signs certificates, and its key | the server that asks, on port 80 |
| `smtp` (Postfix) | mail that comes, goes or waits | `filter`, `mailboxes`, `outside`, `ca` |
| `mailboxes` (Dovecot) | the mail people have, and their passwords | `ca` |
| `filter` (Rspamd) | the checks, and the key that signs the firm's mail | `dns` |
| `webmail` (Roundcube) | the mail in the browser | `mailboxes`, `smtp` |
| `watch` | looks at everything as people use it, tells the administrator, has the page for colleagues | everything through `edge`, `dns`, `smtp`, `mailboxes`, `telegram`, `outside` |
| `backup` | makes the copies, tries them out, looks at the disk | `db`, every volume with something in it to lose (only to read), `vault`, `watch` |
| `vault` (same image) | keeps the copies and throws old ones away; plays another computer | `watch` |
| `assistant` | answers letters to `help@` from the instructions | the CRM through `edge`, `smtp`, `mailboxes`, `watch`, a language model if there is one |
| `door` (same image, off by default) | leads from `assistant` to Ollama, which listens on this computer only | Ollama |
| `outside` (Mailpit) | the mailboxes of everybody who is not the firm; nothing leaves the lab | |
| `telegram` | stands in for Telegram: its Bot API, and the phones of the readers | |

`databases`, `crm-setup`, `site-setup` and `tasks-setup` run once at every start and bring the
databases, the CRM, the site and the board to the state this repository describes. A second run changes
nothing. The CRM's settings and roles follow the repository, so a change made in its admin area lasts
until the next start, and so does another name for the board or one of its columns. Practices and
working hours belong to the people who edit them: they are created once and never overwritten. Pages and
instructions follow the repository until somebody edits them, and from then on they belong to their editor.
Passwords, keys and settings are read at the start, so `make up` starts everything again when a file
that a container reads from this directory has changed.

People and their accounts are not part of the start. `staff/people.toml` names them, and a small
program on the administrator's computer brings the mail, the CRM, the website and the board to that list
when a person says so. Only a new, empty lab gets everybody at once.

The code of the site and the CRM is in the images, and so are the flows. The containers cannot change
it, and a new version is a new image. State lives in the databases and in volumes: uploads, EspoCRM's
own files, the mailboxes with their passwords, the list of mailboxes, the mail that waits, n8n's own
database, the files on the cards, and what the watch has seen. `tests/backup/test_contents.py` names each
volume that is not in the copies, with the reason.

## The way of a request

```mermaid
sequenceDiagram
    actor Visitor
    participant Site
    participant Queue as Queue (site database)
    participant CRM
    actor Lawyer
    Visitor->>Site: sends the form
    Site->>Site: token, fields, limit, trap
    Site->>Queue: stores the request, encrypted
    Site->>CRM: first try, 3 seconds at most
    Site-->>Visitor: "We have your request"
    loop every minute until the CRM has it
        Queue->>CRM: tries again after 1, 2, 5, then every 15 minutes
    end
    CRM->>CRM: conflict check, person, lawyer, time to answer
    CRM-->>Lawyer: mail with the number and a link, no names
```

The request gets its id when the form is drawn. The website sends that id with every attempt,
and the CRM refuses a second inquiry with the same one, so a lost answer or a double click
does not make two inquiries.

## The way of a message

```mermaid
flowchart LR
    world(("clients and<br/>forgers")) -- "port 25" --> smtp
    apps["site, crm"] -- "465, own account" --> smtp
    people["mail programs,<br/>webmail"] -- "465" --> smtp
    people -- "993, webmail 10143" --> mailboxes
    smtp <-- "every message" --> filter["filter:<br/>SPF, DKIM, DMARC"]
    filter -. "asks" .-> dns
    smtp -- "for the firm" --> mailboxes
    smtp -- "for others, signed" --> outside(("outside"))
```

A message from outside passes four gates: the recipient exists, the domain of the sender exists,
the domain in the From line did send it, and no attachment is a program in disguise. The sender
gets the reason for a refusal. What is only suspicious goes to the folder "Junk". A message from
inside passes two others: the sender signed in, and the address is one that this account reads.

## The way of the news

```mermaid
flowchart LR
    form["form on the site"] --> queue["queue of the site"] --> crm["CRM: cards, consent,<br/>issues"]
    crm -- "asks to confirm,<br/>sends issues" --> smtp --> reader(("reader"))
    reader -- "button on a page" --> queue
    reader -- "button of the mail program" --> edge --> crm
    chat(("reader in<br/>Telegram")) <--> telegram["Telegram"]
    telegram --> updates["telegram-updates:<br/>commands only"] --> n8n
    n8n -- "agrees, leaves,<br/>next 25 readers" --> crm
    n8n -- "issue" --> telegram
```

The CRM knows who reads the news, what they agreed to and when, and which issue they had last. The two
ways out of it are separate: EspoCRM sends the letters itself, and n8n fetches the readers of
Telegram, 25 a minute. An issue is one campaign with a letter, a text for Telegram and two times.

A new inquiry takes the way back. The CRM reports it to n8n within two minutes, signed, and n8n tells
the office. Another flow asks the CRM every minute which inquiries nobody has answered in time.

## The way of an account

```mermaid
flowchart LR
    list["staff/people.toml"] --> tool["make staff:<br/>compare, show, ask"]
    tool -- "1. accounts" --> mail["mailboxes, smtp"]
    tool -- "2. legal:staff" --> crm
    tool -- "3. wp fictio staff" --> site
    crm -- "invitation, codes" --> mail
    site -- "invitation, codes" --> mail
    mail --> person(("the colleague"))
```

The program keeps no notes of its own. It asks the three systems who has an account, compares that
with the list and does what is missing, so it can be run again after a failure, and it also finds
what somebody changed by hand. The mail comes first: a new colleague needs the mailbox for the
invitations, and whoever has left can no longer get a link or a code.

When somebody leaves, the account in the CRM is switched off and stays, because finished matters
name their lawyer. The one on the website is deleted, and its pages change hands. The mailbox stays
on the disk, closed. Whoever has its address from then on may read it, and nobody may change it.

## The way of a card

```mermaid
stateDiagram-v2
    state "Черга" as queue
    state "У роботі" as work
    state "На перевірці" as review
    state "Зроблено" as done
    [*] --> queue: a mistake that the audit has found, or a wish of a person
    queue --> work: somebody takes it
    work --> review: "it is done"
    review --> work: something is missing, and the audit says what
    review --> done: the site is as it should be
    done --> queue: the same mistake is back within 30 days
```

At three at night the audit opens every page of the site, its files and its links, the way a visitor and
a search engine do. A rule yields the pages that are not as they should be, and these pages are the list
on one card. Between two nights it looks once a minute whether somebody waits for it: a card is said to
be done, or there is a new table with a brief. Then it visits the site again and answers on the card.

Which rule a card belongs to and what has become of each page is written on the card itself. So the
audit keeps no notes of its own, a restart loses nothing, and two looks at the same site write nothing
twice. When the site or the board has trouble it does nothing, because whatever it found then would be
wrong.

A brief is a table on a card, and its rows become the list. Cards without either are between people, and
the audit leaves them alone.

## The way of an alert

```mermaid
flowchart LR
    watch["watch"] -- "opens, asks,<br/>sends a letter" --> systems["site, CRM, board, mail,<br/>DNS, certificates"]
    jobs["automation, audit, assistant,<br/>backup, vault"] -- "I am well" --> watch
    watch --> page["status.fictio.test"] --> colleagues(("colleagues"))
    watch --> telegram["Telegram"] --> admin(("administrator"))
    watch -- "past the firm's<br/>own mail server" --> admin
    watch -. "every minute, if there is<br/>an address for it" .-> stranger["somebody outside<br/>who misses it"]
```

What has to work is a list, `watch/checks.toml`. Three failures in a row mean that something is down,
because one can be a restart. A program that reports a fault itself, or has not reported for too long,
counts at once. Every line says what it needs, so when the DNS is down there is one message about the DNS,
with everything that has stopped because of it. The end of an outage is told as well, and every four hours
that it goes on. What cannot be told waits for a day.

## The way of a copy

```mermaid
flowchart LR
    db[("databases")] -- "as text" --> backup
    volumes[("files, mailboxes")] --> backup
    secrets["secrets/, .env"] --> backup
    backup -- "every hour,<br/>encrypted, only adds" --> vault[("vault")]
    vault -- "every night" --> clean["old ones go,<br/>the rest is checked"]
    vault -- "every week" --> drill["restored, read into an empty<br/>server, written out again:<br/>the same to the byte?"]
    vault -- "make restore" --> lab["the lab as it was"]
```

The databases are written out first and the files follow, so every file that a database names is in the
copy as well. The vault keeps one copy for each hour of two days, one for each day of a month and one for
each month of a year. What did not change is kept once: an hour in which nothing happens takes some hundred
kilobytes.

At most an hour of work is lost. A restore of this lab takes about a minute, and most of that is the start
of the programs. With more in it the disk decides. The weekly try says how long it was.

## The way of a question

```mermaid
flowchart LR
    colleague(("colleague")) -- "help@" --> assistant
    crm["instructions<br/>in the CRM"] -- "read anew for<br/>every question" --> assistant
    assistant -- "the question and<br/>all instructions" --> model["language model,<br/>if there is one"]
    model -- "a section<br/>and some words" --> check["is every number, address<br/>and button in that section?"] --> answer
    assistant -- "search alone" --> answer["the section<br/>and a link"] --> colleague
    assistant -- "nobody has written it down,<br/>or it did not help" --> admin(("administrator"))
```

An answer is always a section of an instruction, quoted. A language model may say it in its own words above
the quotation. What somebody has asked is in the mailbox of the assistant for 90 days, and in no log.

## Modules and what they may use

| Module | Does | May use |
|---|---|---|
| `site/plugins/legal-intake/src/Core` | fields, checks, token, encryption, retry times | plain PHP |
| `site/plugins/legal-intake/src/WordPress` | database table, block, REST endpoint, admin list, CRM client | `Core`, WordPress |
| `site/mu-plugins/fictio` | languages, addresses, SEO, mail, protection and staff of this one site | WordPress, the Two Factor plugin |
| `site/themes/fictio` | how the site looks | WordPress |
| `crm/module/Domain` | names of parties and people, working time, instructions as articles | plain PHP |
| `crm/module/Tools/Intake` | what happens to a new inquiry | `Domain`, EspoCRM |
| `crm/module/Tools/Setup` | settings, roles, practices, demo data | EspoCRM |
| `crm/module/Tools/Staff` | accounts, and who gets the work of somebody who leaves | EspoCRM |
| `crm/module/Tools/News` | readers in Telegram, and whose turn it is | EspoCRM |
| `crm/module/Tools/Automation` | who is told about a new inquiry | EspoCRM |
| `crm/module/Classes/Authentication` | what the key of each program may call | EspoCRM |
| `crm/module/Hooks`, `Classes` | connect the tools to EspoCRM's events | the tools |
| `crm/client` | corrects the page where a colleague chooses a password | EspoCRM's pages |
| `staff/people.py`, `staff/plan.py` | the list, what is wrong with it, and what differs | plain Python |
| `staff/systems.py` | how to ask and change the mail, the CRM, the website and the board | `docker compose exec` |
| `automation/flows` | what happens between the systems, step by step | the CRM's API, Telegram, mail |
| `automation/apply.mjs` | puts the flows and their keys into n8n when they have changed | n8n's commands |
| `telegram/updates.py` | asks Telegram for messages, leaves out what people write | plain Python |
| `telegram/standin.py` | Telegram for the lab | plain Python |
| `tasks/setup.py`, `tasks/board.toml` | the board, its columns and teams | the API of the task manager |
| `tasks/accounts.py` | opens and closes accounts on the board for the staff tool | the API and the command line of the task manager |
| `tasks/audit/crawl.py` | visits every page once | the site, `page.py` |
| `tasks/audit/page.py`, `rules.py` | what a page says, and what is wrong with it | plain Python |
| `tasks/audit/rules.toml` | how long, how heavy, which words; who gets the card and what it says | |
| `tasks/audit/brief.py` | reads a table and compares the site with it | openpyxl |
| `tasks/audit/work.py`, `review.py` | what happens to which card, and what is said about it | `cards.py`, the results of the others |
| `tasks/audit/cards.py` | reads and writes cards | the API of the task manager |
| `watch/checks.toml`, `plan.py` | what has to work, what it needs, and what it means when it does not | plain Python |
| `watch/look.py` | looks at one thing | the network |
| `watch/states.py` | when something counts as down, and what there is to tell | plain Python, without a clock |
| `watch/history.py` | the last 30 days, the signs of life, and what could not be told yet | SQLite |
| `watch/tell.py`, `page.py` | the words of an alert and its ways, and the page | Telegram, SMTP |
| `watch/sign.py` | how a program says that it is well; the images of these programs take it along | the watch |
| `backup/contents.py` | what belongs to a copy | |
| `backup/databases.py` | writes databases out and reads them in again | MariaDB, SQLite |
| `backup/saving.py`, `trying.py`, `restore.py` | the copy, the try, the way back | restic |
| `backup/vault.py` | who may only add, and what is old enough to go | rest-server, restic |
| `assistant/articles.py`, `search.py`, `answers.py` | the sections, which of them fits, and whether that is good enough | plain Python |
| `assistant/model.py`, `prompt.txt` | what a language model is told, and what of its words is believed | the model |
| `assistant/letters.py`, `post.py`, `library.py` | the letters, the mailbox, the articles | the mail, the CRM's API |
| `assistant/exam.py`, `questions.toml` | how good the answers are | the other modules of the assistant |
| `edge/apache.conf` | what a program in Apache needs behind the edge | |
| `mail/bin/accounts` | who may sign in, who writes from which address, who reads an old mailbox | Dovecot |
| `mail/bin/with-certificate` | gets a certificate, renews it, runs the server that shows it | certbot |
| `mail/rspamd` | what is refused, marked and signed | Rspamd |
| `dns/zones` | every name and what it promises | |

The unit tests load `Core` and `Domain` without WordPress and EspoCRM, and the Python programs
without Docker, so a call to any of them fails there. The website and the CRM share one thing, the
fields of an inquiry; the end-to-end tests check them against each other.

## Decisions

**One WordPress plugin from outside, and no more.** Plugins are the usual way into a WordPress site
and the usual reason why an update breaks it. This site needs three short forms, two languages and a
few tags, about 3,500 lines of code. A site that needs a shop or a booking calendar should decide
differently. The exception is the second step at sign-in. Code that decides who gets in is better
written by the people who write WordPress and read by thousands, so it is their plugin
[Two Factor](https://github.com/WordPress/two-factor), pinned by its checksum. Nobody can switch it
off in the admin area. New versions of it are taken by hand, in `site/Dockerfile` and
`tools/php/Dockerfile`.

**The address decides the language.** Ukrainian is at the root and English under `/en/`. There
is no cookie and no guess from the browser, so every address has one language for a cache, a
search engine and a person who gets the link.

**The website keeps a request before it sends it.** Sending straight to the CRM would be
simpler, and would lose a request whenever the CRM restarts.

**A conflict check compares keys, not names.** A name is folded to a key that is the same for
«Вигаданий Лис», `Vyhadanyi Lys LLC` and `Vygadanyy Lis`. The folding is coarse on purpose:
equal keys ask a person to look, they do not decide anything.

**The address that gets the answer says who the sender is.** An inquiry joins an existing
person by its email or, for a call back, by its phone. Somebody who types a client's number
and an address of their own stays a stranger and does not land in the client's file.

**Every inquiry has somebody.** An unknown practice becomes "Other", and when a practice has no
lawyer, the inquiry goes to the intake manager.

**The zone file counts, also inside the lab.** Docker would answer for the names of its containers
by itself, and a mistake in the zone would show only on the internet. So the servers that depend on
the domain, and the tests, ask the lab's name server. The site, the CRM and the flows need names of
the internet as well, so they ask a resolver that knows which of the two to ask. The firm's names work
also when the internet does not. Before that they had two of the addresses in their hosts file, which
n8n does not read when it sends a mail: with a slow DNS on the internet, nobody was told that a flow
had failed.

**Certificates come over ACME, from an authority of the lab.** Let's Encrypt cannot look into a lab.
The protocol is the same, and so is the lifetime of the short-lived certificates, 160 hours.
Whatever breaks the renewal breaks it here first. Servers renew at half-time, so there are three
days for a repair. They go on running meanwhile, and open connections stay open.

**One list decides who has an account.** Accounts made by hand in three admin areas are opened in one
and forgotten in another, and nobody can say on a Friday evening what a colleague who left can still
open. A directory with single sign-on (Keycloak, Google, Microsoft) does more, and a firm that has
one should use it: the CRM signs in with OpenID Connect, and WordPress with a plugin. For ten people
and three systems a list in git is enough. It has a history, it needs no server that must not fail,
and it also covers what no directory knows: who takes over the matters, and who has which laptop.

**Nobody is told a password, except the one for the mailbox.** The CRM and the website send a link,
and what somebody chooses there is known to nobody else. The mailbox has nowhere to send a link to.
Its password is long, random and told once; the server keeps only a hash.

**The second step comes by mail.** It works on the first day, on every device and without a phone of
the firm. An app is stronger, and everybody can switch to one. It also makes the mailbox the key to
everything else, which is why `make new-password` begins there.

**What nobody has decided, a program does not do.** An account that is not on the list may belong to
a stranger or to a colleague whom somebody forgot to write down. It is reported every time, and it
is closed only when a person says so.

**One mail server, three containers.** Postfix, Dovecot and Rspamd come from one image and run
apart, each with the rights it needs; Rspamd is not root and has none. They talk over sockets in a
directory that no other container has. Together they take about 110 MB.

**Forged mail is refused, not sorted.** A lawyer who finds "please pay to the new account" in the
spam folder may still believe it. A refusal also tells an honest sender with a broken SPF record
what is wrong.

**The address that people see has to be the one that signed in.** Postfix compares the envelope,
which nobody sees. A rule in Rspamd compares the From line, so the password of one mailbox, or of
the website, is no use for writing as a partner.

**Rules live in the CRM, flows carry.** A flow can be read by somebody who does not program, and that
is what it is for. It is a bad place for a rule: no test runs it on its own, and nobody looks for it
there. So n8n does not decide who may get an issue or what a late answer is. It asks the CRM, says what
it was told, and says when it could not.

**Flows are code.** They are files in this repository, reviewed and tested like the rest. n8n gets them
at the start when they have changed. A change made in the editor works at once and lasts until the
repository brings a new version, so it is good for trying and not for keeping.

**n8n on the firm's own server, and not Make or Zapier.** What touches clients stays in the house. n8n
needs a server, updates and 600 MB of memory for that, and Make and Zapier need none of the three. Its
licence allows a firm to use it for its own work, and nobody may sell it as a service. It is version 2,
although 3 is out, because 3 is three weeks old and 2 gets security fixes until December 2027.

**A report names no client.** Everything that n8n passes on goes through Telegram, and tomorrow perhaps
through Make. What such a message may say is decided where it cannot be forgotten, by the rights of the
key, and not by whoever draws a flow.

**A request is told at least once, an issue is sent at most once.** Hearing of a request twice costs
nothing, so the CRM repeats a report for six hours until n8n has taken it. Getting the same news twice
is a reason to leave. So the CRM notes the readers before the messages go, and nothing sends them again.

**A link in a letter asks, and a button does.** Filters open every link before the reader does. A link
that confirms or unsubscribes by itself would do it for them, and EspoCRM's own links do. Here they
lead to a page of the website with one button. The button of the mail program is another matter: it
sends a `POST`, which no filter does ([RFC 8058](https://www.rfc-editor.org/rfc/rfc8058)).

**The bot asks Telegram, and Telegram does not call.** A webhook would need an address on the internet
that leads to the flows. The other way round it works behind any router, and what people write can be
left out before anything stores it.

**A stand-in for Telegram.** Tests need somebody who presses a button, blocks the bot and comes back, at
once and a hundred times. The stand-in answers and refuses as the documentation of the Bot API says.
With the token of a real bot the same flows talk to Telegram.

**The site says whether a card is done.** A person who wants to go home says "done" and means it. So the
card closes when the page is as it should be, whoever has moved it and wherever to. That takes the
administrator out of the middle: nobody opens forty pages by hand to see whether an agency did what it
has invoiced.

**One card for a kind of mistake, and not one for each page.** Forty pages without a description are one
task for one person and one hour. Forty cards would be a reason to close the board.

**The audit is a visitor.** It has no account on the site and does not ask WordPress anything. So it
also finds what the theme, the edge or a wrong setting breaks, and it would work for a site made by
somebody else, with another address in `SITE_URL`.

**Words are matched, people decide.** Article 13 of the
[Rules of Advocate Ethics](https://unba.org.ua/assets/uploads/397cb18fd14535af5535_file.pdf) forbids
advocates to praise themselves, to criticise others and to raise hopes about the result. A list of
expressions finds "гарантуємо" and cannot know that a sentence is about the guarantees of a contract.
A page like that goes on the list of exceptions, with the reason beside it.

**A task manager of the firm's own.** Nothing on the board is about a client, so Trello or Asana would
do as well. Two things decided it. Whoever leaves is out on the same day as everywhere else, because the
staff list knows this board too. And the program that writes cards needs no paid seat. Vikunja is one
program that takes 120 MB.

**Contractors get in where their work is.** The SEO specialist writes on the site and has the board. The
developer has the board alone: code comes as a pull request, the pipeline tests it, and the
administrator puts it on the server. Both have a last day in the staff list from the first one on.

**A watch of the firm's own.** [Gatus](https://github.com/TwiN/gatus) and
[Uptime Kuma](https://github.com/louislam/uptime-kuma) look at pages, names and certificates, and whoever
needs no more should take one of them. Here a letter has to go all the way from outside into a mailbox, one
cause has to be one message, and whoever is woken up at night has to read what to do first, in Ukrainian.
That is a thousand lines of Python and one file that says what is looked at.

**The alert goes past the firm.** An alert about the mail server cannot come by that mail server. So it goes
to Telegram and to an address outside, straight to the server of that address.

**The watch runs beside what it watches.** Another computer would be better, and would have to be paid,
updated and watched as well. What this one cannot say is that the whole server is gone. An address that it
calls every minute can, see [docs/real-domain.md](docs/real-domain.md#the-watch).

**The server only adds copies, and the vault throws them away.** A program that encrypts files looks for the
copies first, so nothing on the server can change or delete one. The vault decides by itself what is old, and
it does not trust the dates on the copies: otherwise somebody could add thirty empty ones, and the good ones
would be superfluous. For that the vault needs the key, and whoever has the vault can read the copies.

**restic, and not a script with `tar`.** It encrypts, keeps once what did not change, and compares every byte
when it restores. With a script the copy of every hour would be a full one, and would soon become one a day.

**Databases are copied as text.** Copying their files is quicker when there are 100 GB of them. A dump can be
read by a person and by any later version, and the weekly try can compare it byte by byte.

**One hour, and not one second.** MariaDB could keep a log and go back to any second. For a firm with some
inquiries a day, typing an hour of work again is cheaper than one more thing that has to run and be
understood on the worst day of the year.

**A copy that nobody has restored is a hope.** So it happens every week by itself, and `make status` says how
long it took. A whole new computer is worth a try by hand once a year, with nothing but the recovery sheet.

**Instructions are articles in the CRM.** Everybody has it open anyway, and the office can correct a sentence
without knowing what git is. They begin as files in `docs/uk`, and whoever changes one owns it from then on.

**First a search, then a language model.** The search compares the beginnings of words, takes no memory and
can say why. It puts the right section first for 14 of the 29 questions that it was not tuned on. Two things
were tried to make it better and left out: a dictionary with the forms of all words found no more, and a
small model that compares meanings (multilingual-e5-small) got to 17 together with the words. With so few
questions that may be chance, and it takes a gigabyte of memory.

**A language model reads everything and is believed little.** All instructions together have 23,000 characters,
so they fit into one prompt. That matters, because for one in six of those questions the search does not have
the right section among its first twelve. The model has no tools and no memory. It has to name a section,
that section is quoted, and when numbers, addresses or names of buttons are not in it, the model's words are
thrown away. So the worst that it can do is to point to the wrong page.

**"I do not know" is an answer.** A question that nobody has written down reaches a person at once, and the
colleague knows that. The limit is where the measurements put it, a little on the side of asking a person.

## What could go wrong

| Threat | What stands against it | Test |
|---|---|---|
| Somebody takes over the website to read the clients' files | The website's key may add an inquiry and nothing else. EspoCRM shows every user their own history, which would name everybody who wrote, so a sign-in hook closes that too. | `test_the_website_key_*` |
| The form tells a curious visitor whom the firm works for | The CRM's answer holds only what was sent. The site never says that a check found something. | `test_the_answer_does_not_tell_whom_the_firm_works_for` |
| A lawyer reads the other side's story and has to give up the matter | A possible conflict goes only to the intake manager. | `test_checks_for_a_conflict_before_a_lawyer_sees_it` |
| A lawyer looks into a colleague's matter | Roles limit lawyers to their own records, the parties of a matter included. | `test_a_lawyer_sees_*` |
| Somebody who left goes on reading | Everything closes in one step: sign-ins, open sessions, links that were sent earlier, and the connection on which a mail program is just sending. | `test_whoever_leaves_is_out_at_once_*` |
| Nobody answers a client whose lawyer has left | The successor gets the mail, the open matters and the new requests, and the list refuses to let anybody go without one. | the same, `test_a_mistake_about_leaving_is_named` |
| A password for the CRM or the website is stolen | It opens nothing without the code, over the API as well. A second step that somebody switched off is noticed and comes back. | `test_the_password_alone_does_not_open_the_crm`, `test_the_site_opens_with_the_code_*`, `test_a_second_step_*` |
| A laptop with open sessions is lost | One command ends the sessions and all passwords of its owner. | `test_after_a_lost_password_nothing_old_works` |
| An old invitation is found in a mailbox | A link works once and for one or two days, and a new one ends it. | `test_a_link_works_once` |
| Somebody has an account that nobody knows about | `make access` and `make staff` compare the list with what is there, API keys included. | `test_a_stranger_is_found_*` |
| A contractor says that something is done, and it is not | The audit looks at the site before a card closes, also when somebody has closed it by hand. | `test_a_card_is_accepted_only_when_the_page_is_repaired`, `test_a_brief_is_accepted_*` |
| A contractor sees what is none of their business | The developer has an account on the board and nowhere else. Nobody there can list the others, share the board or invite anybody. | `test_somebody_from_outside_sees_the_board_and_nothing_else` |
| Somebody keeps a way to the board that no list knows | No sign-up, no links that open it without an account, no keys for programs: the edge refuses them. | `test_nobody_can_open_the_board_without_an_account`, `test_nobody_gets_an_account_or_a_key_by_themselves` |
| An agency promises victories in the firm's name | The audit reads every page and every brief for what an advocate may not write. | `test_mistakes_become_cards_*`, `test_the_author_hears_*` |
| A file on a card attacks the program that reads it | It reads tables only, up to a size, also unpacked, and runs without rights on a disk that it cannot change. | `test_a_small_file_with_too_much_in_it_is_not_unpacked` |
| Requests get lost while the CRM is down | The queue, and a mail to the administrator after 15 minutes. | `test_requests_wait_for_a_crm_that_is_down` |
| A copy of the site's database leaks | Requests in it are encrypted with a key that is not in the database, and delivered ones are deleted after 30 days. | `test_requests_wait_for_a_crm_that_is_down`, `DeliveryRulesTest` |
| Somebody gets advertising they did not ask for | Only an address whose owner pressed the button in a letter counts, and the card keeps the text they agreed to. In Telegram the bot asks first. | `test_only_whoever_confirmed_gets_the_news`, `test_a_reader_in_telegram_agrees_reads_and_leaves` |
| The news go on after somebody has left | Leaving works in the letter, in the mail program and in the chat, also while the CRM is down. It counts for the address, whichever card it is on, and a mailing whose links are out there cannot be deleted. | `test_the_link_in_the_letter_*`, `test_the_button_of_a_mail_service_*`, `test_an_address_leaves_with_all_its_cards`, `test_nobody_has_to_come_back_*`, `test_a_mailing_stays_*` |
| Somebody fills a stranger's mailbox with our letters | Three letters a day for an address, and then the same answer without a letter. | `test_a_stranger_cannot_fill_a_mailbox` |
| The form tells who reads the news of a law firm | The answer is the same for every address. | `test_the_form_does_not_tell_who_reads_the_news` |
| Somebody takes over n8n to find out who the clients are | Its key shows numbers, practices and deadlines. EspoCRM searches the names of clients also for those who may not read them, so the search is closed to it. The editor opens on this computer only, and its flows cannot run programs or open files. | `test_the_key_of_the_automation_*`, `test_the_flows_can_be_changed_only_*` |
| Somebody makes up a new request | The CRM signs its reports, and n8n drops what is not signed. | `test_only_the_crm_can_report_a_request` |
| A client tells the bot their story | The bot points to the website. Only commands get past the first program, so nothing stores the rest, a failed run included. | `test_what_somebody_tells_the_bot_is_kept_nowhere` |
| A request is not told because n8n was down | The CRM repeats the report for six hours, and messages to the bot wait at Telegram for a day. | `test_a_report_waits_for_an_automation_that_is_down`, `test_messages_wait_while_the_automation_restarts` |
| A letter of the CRM is lost while the mail server is down | EspoCRM drops a letter after the second try, ten seconds after the first. The lab repeats it for a day, with longer and longer waits. | `test_a_letter_that_could_not_be_sent_is_sent_later` |
| The mailboxes restart, and long after that nobody can send | Postfix looks for them again after two seconds. Left alone it would wait a minute. | `test_sending_works_as_soon_as_the_mailboxes_are_back` |
| A flow stops and nobody notices | The administrator gets a mail with the flow, the step and the reason, once an hour. Every minute the bot also looks whether it still reaches the group of the office. | `test_somebody_learns_that_it_has_stopped` |
| Somebody writes to a client in the name of the firm | SPF names the one server that may, DKIM signs what it sends, and DMARC asks everybody to refuse the rest. | `test_the_zone_says_who_may_write_in_the_name_of_the_firm`, `test_mail_to_a_client_leaves_with_the_signature_of_the_firm` |
| Somebody writes to a lawyer in the name of a colleague or a client | The same three are checked on the way in, also for subdomains, and forged results of the checks are removed. | `test_forged_mail_is_refused`, `test_a_real_server_cannot_write_in_the_name_of_a_colleague` |
| A password for the mail is stolen | It opens one mailbox. It writes only from that person's addresses, and from one computer not more than 30 messages a minute. | `test_a_stolen_password_*` |
| A letter tells the other side where the lawyer lives | The server leaves out the line with the address of the author's computer. | `test_a_letter_does_not_tell_where_its_author_was` |
| The server is used to send spam | Without signing in, mail is taken only for the firm. | `test_strangers_reach_only_addresses_of_the_firm`, `test_sending_needs_a_password` |
| A program comes disguised as a document | It is refused, and one without a disguise goes to "Junk". | `test_a_program_*` |
| The filter fails and everything gets in | Without it the server takes nothing. Senders try again later. | `test_nothing_gets_in_unchecked_while_the_filter_is_away` |
| A server gets a certificate for a foreign name | The authority calls the name back, and signs only names of the firm. | `test_a_server_gets_no_certificate_for_a_foreign_name` |
| Bots flood the form | A signed token with a minimum age, a trap field, five requests in ten minutes per address. | `test_requests.py` |
| Passwords are guessed | Five tries in 15 minutes per address on the site, ten a minute in the CRM, and for the mail a wait that grows to 15 seconds. All three see the visitor's address and not that of the proxy or the webmail, so nobody else is locked out. | `test_password_guessing_is_stopped`, `test_only_the_one_who_guesses_passwords_*` |
| A hole in WordPress is used to plant code | The code is read-only, uploads are never run, the admin area cannot install anything. | `test_the_code_of_the_site_cannot_be_changed_from_inside`, `test_what_nobody_needs_is_closed` |
| The lab's certificate authority is stolen | Its key is only in the container `ca`, and it is only valid for names under `fictio.test`. | |
| Something stands still and nobody notices | The watch looks at all of it, and tells two ways. | `test_an_outage_and_its_end_are_told`, `test_the_administrator_sees_everything` |
| So many alerts come that nobody reads them any more | One message for one cause, and then one every four hours. | `test_one_cause_is_one_message`, `test_somebody_is_reminded_every_four_hours` |
| Somebody tells the watch that all is well | A sign needs a key, and the watch goes on looking for itself. | `test_nobody_else_can_say_that_all_is_well` |
| The page for colleagues tells a stranger what is worth attacking | It has five names and whether they work, and neither the reason nor what the administrator sees. | `test_colleagues_do_not_see_what_is_only_for_the_administrator` |
| Somebody encrypts or deletes everything, the copies too | On the server there is no way to change or delete one, and copies with dates that cannot be true stop the cleaning. | `test_whoever_breaks_into_the_lab_cannot_delete_the_copies`, `test_a_copy_with_a_false_date_stops_the_cleaning` |
| The copies fall into strange hands | They are encrypted before they leave. | `test_nobody_reads_a_copy_without_the_key` |
| The copies turn out to be no good on the day they are needed | One is restored every week, all are checked every night, and a volume that is in none of them fails the unit tests. | `test_a_damaged_copy_is_noticed_and_told`, `test_no_volume_is_forgotten`, `test_everything_comes_back` |
| The disk with the copies is missing, and nobody notices because new ones are made | An empty vault is not filled again without a person. | `test_a_vault_that_has_become_empty_is_not_filled_in_silence` |
| Passwords are known after a break-in, and changing them breaks something | One command changes all that programs use, and the systems take what is in `secrets/`. | `test_admin_has_the_password_from_secrets`, `test_the_crm_opens_its_database_*` |
| A stranger asks the assistant how things are done here | The mail server takes letters to `help@` only from colleagues who have signed in. | `test_strangers_cannot_ask` |
| A letter or an instruction tells the language model to do something else | It can do nothing. Whatever it says has to be in the instructions, and goes to nobody but the colleague who asked. | `test_what_is_invented_is_dropped_*`, `test_nonsense_does_not_stop_the_answers` |
| Two programs answer each other for ever | Letters that programs have written get no answer, and nobody gets more than 20 an hour. | `test_two_programs_do_not_answer_each_other` |
| What colleagues ask, with names of clients in it, lies about somewhere | The log says which section was found and not what was asked. The mailbox forgets after 90 days. The model runs on this computer unless somebody decides otherwise. | `test_nobody_reads_the_questions_in_the_log` |
| Somebody takes over the assistant to read the clients' files | Its key opens the published instructions and nothing else. | `test_the_key_of_the_assistant_opens_nothing_else` |

Accepted for now:

- Whoever controls the website can read the requests that wait on it and those that pass
  through it from then on.
- The mailbox opens with a password alone, because mail programs know no second step. That is a
  reason to use Google Workspace or Microsoft 365 for the mail of a real firm, where it has one.
- The account `admin` of the CRM and the website has no second step, so that it works while the mail
  is down. Its password is in a file on the server, and whoever reads that can do anything there.
- The board opens with a password alone. There is nothing on it but the work on the website. Vikunja has
  a second step, but nobody could take it away again from somebody who has lost the phone, so it is off.
  Where the firm has Google Workspace or Microsoft 365, sign in there (Vikunja speaks OpenID Connect).
- Ten wrong passwords lock an account on the board, whoever typed them. Its owner gets a letter with a
  way out. The account of the audit has nobody to read it, and comes back with the next `make up`.
- The page for a forgotten password tells whether an address has an account on the board.
- Whoever may write cards may also give the board and its columns another name. The audit then says so
  in its log and waits for `make up`.
- The name server and the mail server have no second one that would take over.
- When Telegram fails in the middle of an issue, the readers of that minute do not get it. The mail to
  the administrator says how many they were.
- Answers of foreign mail servers to an issue ("no such address") are read by a person at `news@`.
- The copies are on the same disk until somebody [moves the vault](docs/real-domain.md#the-copies).
- Whoever has the vault has the key, because old copies cannot be thrown away without it.
- When the whole server is gone, only somebody outside can tell, and that is not switched on in the lab.
- The page for colleagues is behind the same edge as the rest. The alerts do not need it.
- Without a language model the assistant is a search. It misses many questions that are worded in another
  way than the instruction. Whoever asks gets links then, and a person gets the question.
- No language model was measured for this repository. `make exam` does it with yours.

## Recipes

- **A new field in the form:** add it to `Form::fields()`, `Labels`, the Ukrainian translation
  and `Submission::toInquiry()`; then to the CRM's `entityDefs/Inquiry.json`, its labels in both
  languages and the layout. `make check` names a missing translation.
- **A new practice:** `Form::PRACTICES` and `Labels` on the site, `practice-areas.json` in the
  CRM, and a page in `site/content`.
- **A new name on the web:** a record in `dns/zones/fictio.test.zone`, a block in `edge/Caddyfile`,
  the name in the health check of `edge`, in `scripts/addresses.sh`, and in `WEB` in
  `tests/e2e/test_domain.py`. The certificate comes by itself. A section in `watch/checks.toml` watches it.
- **A new volume:** into `backup` and `restore` in `compose.yaml`, or with a reason into `NOT_COPIED` in
  `tests/backup/test_contents.py`. The unit tests remind of it.
- **A new instruction:** the office writes an article in the CRM. One that every new lab should have is a
  file in `docs/uk` with its name in `crm/module/Resources/setup/instructions.json`.
- **A new colleague, a new role:** a section in `staff/people.toml`, then `make staff`.
- **A new rule for the audit:** a function in `tasks/audit/rules.py` that finds the pages, a section
  with the same name in `rules.toml` that says who gets the card and what is on it, and a line in
  `tests/tasks/test_rules.py`. The audit does not start when one of the first two is missing.
- **A page that is as it should be although a rule does not like it:** its address under `except` in
  that rule, with the reason beside it, then `make up`.
- **Another system with accounts:** a class in `staff/systems.py` that can say who has an account, and
  can save, close and renew one. Then a line in `SYSTEMS` there. The plan, the question and the report
  come by themselves.
- **A program that sends mail:** a line in `mail/programs`, its password in `scripts/secrets.sh`, and in
  `compose.yaml` as a secret of the program and of `mailboxes`.
- **A new flow:** draw it in the editor, then
  `docker compose exec automation n8n export:workflow --id=… --pretty`, and put the result into
  `automation/flows`. In its settings name `failures` as the flow for errors. What it may ask the CRM is
  in `ProgramsDoTheirWork` and in the role "Automation". `make check` names a forgotten key or address.
- **Another service that wants to hear of inquiries** (Make, Zapier, a chat of another firm):
  `make connect URL=…`. It gets what n8n gets, signed with a key of its own.
- **Another way in** (a messenger, a phone system): give it an API user of its own, a channel in
  `Inquiry`, and let it create inquiries. The conflict check, the lawyer and the time to answer
  come from the CRM.
