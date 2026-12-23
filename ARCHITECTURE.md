# Architecture

## The parts

| Service | Owns | Talks to |
|---|---|---|
| `edge` (Caddy) | HTTPS for all names, the only published ports (loopback) | `site`, `crm`, `webmail`, `outside`, `ca` |
| `site` (WordPress on Apache) | pages, forms, requests that wait for the CRM | `db`, `smtp`, the CRM through `edge` |
| `site-cron` (same image) | everything WordPress does on a timer, every minute | the same as `site` |
| `crm` (EspoCRM on Apache) | inquiries, clients, matters, who may see what | `db`, `smtp` |
| `crm-daemon` (same image) | EspoCRM's jobs, its mail among them | `db`, `smtp` |
| `db` (MariaDB) | two databases, `site` and `crm`, each with its own account | |
| `dns` (NSD) | the firm's zone, and that of an invented client | |
| `ca` (Caddy) | the authority that signs certificates, and its key | the server that asks, on port 80 |
| `smtp` (Postfix) | mail that comes, goes or waits | `filter`, `mailboxes`, `outside`, `ca` |
| `mailboxes` (Dovecot) | the mail people have, and their passwords | `ca` |
| `filter` (Rspamd) | the checks, and the key that signs the firm's mail | `dns` |
| `webmail` (Roundcube) | the mail in the browser | `mailboxes`, `smtp` |
| `outside` (Mailpit) | the mailboxes of everybody who is not the firm; nothing leaves the lab | |

`databases`, `crm-setup` and `site-setup` run once at every start and bring the databases, the
CRM and the site to the state this repository describes. A second run changes nothing. The
CRM's settings and roles follow the repository, so a change made in its admin area lasts until
the next start. Practices, working hours and pages belong to the people who edit them: they are
created once and never overwritten. Passwords and keys are read at the start, so `make up` starts
everything again when a file in `secrets/` has changed.

People and their accounts are not part of the start. `staff/people.toml` names them, and a small
program on the administrator's computer brings the mail, the CRM and the website to that list when a
person says so. Only a new, empty lab gets everybody at once.

The code of the site and the CRM is in the images. The containers cannot change it, and a new
version is a new image. State lives in the databases and in volumes: uploads, EspoCRM's own files,
the mailboxes with their passwords, the list of mailboxes and the mail that waits.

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

## Modules and what they may use

| Module | Does | May use |
|---|---|---|
| `site/plugins/legal-intake/src/Core` | fields, checks, token, encryption, retry times | plain PHP |
| `site/plugins/legal-intake/src/WordPress` | database table, block, REST endpoint, admin list, CRM client | `Core`, WordPress |
| `site/mu-plugins/fictio` | languages, addresses, SEO, mail, protection and staff of this one site | WordPress, the Two Factor plugin |
| `site/themes/fictio` | how the site looks | WordPress |
| `crm/module/Domain` | names of parties and people, working time | plain PHP |
| `crm/module/Tools/Intake` | what happens to a new inquiry | `Domain`, EspoCRM |
| `crm/module/Tools/Setup` | settings, roles, practices, demo data | EspoCRM |
| `crm/module/Tools/Staff` | accounts, and who gets the work of somebody who leaves | EspoCRM |
| `crm/module/Hooks`, `Classes` | connect the tools to EspoCRM's events | the tools |
| `crm/client` | corrects the page where a colleague chooses a password | EspoCRM's pages |
| `staff/people.py`, `staff/plan.py` | the list, what is wrong with it, and what differs | plain Python |
| `staff/systems.py` | how to ask and change the mail, the CRM and the website | `docker compose exec` |
| `mail/bin/accounts` | who may sign in, who writes from which address, who reads an old mailbox | Dovecot |
| `mail/bin/with-certificate` | gets a certificate, renews it, runs the server that shows it | certbot |
| `mail/rspamd` | what is refused, marked and signed | Rspamd |
| `dns/zones` | every name and what it promises | |

The unit tests load `Core` and `Domain` without WordPress and EspoCRM, and the plan without Docker, so
a call to any of them fails there. The website and the CRM share one thing, the fields of an inquiry; the end-to-end
tests check them against each other.

## Decisions

**One WordPress plugin from outside, and no more.** Plugins are the usual way into a WordPress site
and the usual reason why an update breaks it. This site needs one form, two languages and a few
tags, about 2,900 lines of code. A site that needs a shop or a booking calendar should decide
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
the domain, and the tests, ask the lab's name server. Only the site and the CRM have two of the
addresses in their hosts file, because they use the DNS of the internet for everything else.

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

## What could go wrong

| Threat | What stands against it | Test |
|---|---|---|
| Somebody takes over the website to read the clients' files | The website's key may add an inquiry and nothing else. EspoCRM shows every user their own history, which would name everybody who wrote, so a sign-in hook closes that too. | `test_the_website_key_*` |
| The form tells a curious visitor whom the firm works for | The CRM's answer holds only what was sent. The site never says that a check found something. | `test_the_answer_does_not_tell_whom_the_firm_works_for` |
| A lawyer reads the other side's story and has to give up the matter | A possible conflict goes only to the intake manager. | `test_checks_for_a_conflict_before_a_lawyer_sees_it` |
| A lawyer looks into a colleague's matter | Roles limit lawyers to their own records, the parties of a matter included. | `test_a_lawyer_sees_*` |
| Somebody who left goes on reading | Everything closes in one step: sign-ins, open sessions, links that were sent earlier, and the connection on which a mail program is just sending. | `test_whoever_leaves_is_out_at_once_and_a_colleague_takes_over` |
| Nobody answers a client whose lawyer has left | The successor gets the mail, the open matters and the new requests, and the list refuses to let anybody go without one. | the same, `test_a_mistake_about_leaving_is_named` |
| A password for the CRM or the website is stolen | It opens nothing without the code, over the API as well. A second step that somebody switched off is noticed and comes back. | `test_the_password_alone_does_not_open_the_crm`, `test_the_site_opens_with_the_code_*`, `test_a_second_step_*` |
| A laptop with open sessions is lost | One command ends the sessions and all passwords of its owner. | `test_after_a_lost_password_nothing_old_works` |
| An old invitation is found in a mailbox | A link works once and for one or two days, and a new one ends it. | `test_a_link_works_once` |
| Somebody has an account that nobody knows about | `make access` and `make staff` compare the list with what is there, API keys included. | `test_a_stranger_is_found_*` |
| Requests get lost while the CRM is down | The queue, and a mail to the administrator after 15 minutes. | `test_requests_wait_for_a_crm_that_is_down` |
| A copy of the site's database leaks | Requests in it are encrypted with a key that is not in the database, and delivered ones are deleted after 30 days. | `test_requests_wait_for_a_crm_that_is_down`, `DeliveryRulesTest` |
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

Accepted for now:

- Whoever controls the website can read the requests that wait on it and those that pass
  through it from then on.
- The mailbox opens with a password alone, because mail programs know no second step. That is a
  reason to use Google Workspace or Microsoft 365 for the mail of a real firm, where it has one.
- The account `admin` of the CRM and the website has no second step, so that it works while the mail
  is down. Its password is in a file on the server, and whoever reads that can do anything there.
- The name server and the mail server have no second one that would take over.
- There are no backups (0.6).

## Recipes

- **A new field in the form:** add it to `Form::fields()`, `Labels`, the Ukrainian translation
  and `Submission::toInquiry()`; then to the CRM's `entityDefs/Inquiry.json`, its labels in both
  languages and the layout. `make check` names a missing translation.
- **A new practice:** `Form::PRACTICES` and `Labels` on the site, `practice-areas.json` in the
  CRM, and a page in `site/content`.
- **A new name on the web:** a record in `dns/zones/fictio.test.zone`, a block in `edge/Caddyfile`,
  the name in the health check of `edge`, and one in `WEB` in `tests/e2e/test_domain.py`. The
  certificate comes by itself.
- **A new colleague, a new role:** a section in `staff/people.toml`, then `make staff`.
- **Another system with accounts:** a class in `staff/systems.py` that can say who has an account, and
  can save, close and renew one. Then a line in `SYSTEMS` there. The plan, the question and the report
  come by themselves.
- **A program that sends mail:** a line in `mail/programs`, its password in `scripts/secrets.sh`, and in
  `compose.yaml` as a secret of the program and of `mailboxes`.
- **Another way in** (a messenger, a phone system): give it an API user of its own, a channel in
  `Inquiry`, and let it create inquiries. The conflict check, the lawyer and the time to answer
  come from the CRM.
