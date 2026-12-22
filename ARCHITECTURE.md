# Architecture

## The parts

| Service | Owns | Talks to |
|---|---|---|
| `edge` (Caddy) | TLS, the names, the only published ports (loopback) | `site`, `crm`, `mail` |
| `site` (WordPress on Apache) | pages, forms, requests that wait for the CRM | `db`, `mail`, the CRM through `edge` |
| `site-cron` (same image) | everything WordPress does on a timer, every minute | the same as `site` |
| `crm` (EspoCRM on Apache) | inquiries, clients, matters, who may see what | `db`, `mail` |
| `crm-daemon` (same image) | EspoCRM's jobs, its mail among them | `db`, `mail` |
| `db` (MariaDB) | two databases, `site` and `crm`, each with its own account | |
| `mail` (Mailpit) | all mail of the lab; nothing leaves it | |

`databases`, `crm-setup` and `site-setup` run once at every start and bring the databases, the
CRM and the site to the state this repository describes. A second run changes nothing. The
CRM's settings and roles follow the repository, so a change made in its admin area lasts until
the next start. Practices, working hours and pages belong to the people who edit them: they are
created once and never overwritten.

The code of the site and the CRM is in the images. The containers cannot change it, and a new
version is a new image. State lives in the databases and in the volumes for uploads and for
EspoCRM's own files.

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

## Modules and what they may use

| Module | Does | May use |
|---|---|---|
| `site/plugins/legal-intake/src/Core` | fields, checks, token, encryption, retry times | plain PHP |
| `site/plugins/legal-intake/src/WordPress` | database table, block, REST endpoint, admin list, CRM client | `Core`, WordPress |
| `site/mu-plugins/fictio` | languages, addresses, SEO, mail, protection of this one site | WordPress |
| `site/themes/fictio` | how the site looks | WordPress |
| `crm/module/Domain` | names of parties and people, working time | plain PHP |
| `crm/module/Tools/Intake` | what happens to a new inquiry | `Domain`, EspoCRM |
| `crm/module/Tools/Setup` | settings, roles, practices, demo data | EspoCRM |
| `crm/module/Hooks`, `Classes` | connect the tools to EspoCRM's events | the tools |

The unit tests load `Core` and `Domain` without WordPress and EspoCRM, so a call to either
fails there. The website and the CRM share one thing, the fields of an inquiry; the end-to-end
tests check them against each other.

## Decisions

**No third-party WordPress plugins.** Plugins are the usual way into a WordPress site and the
usual reason why an update breaks it. This site needs one form, two languages and a few tags,
about 2,700 lines of code. A site that needs a shop or a booking calendar should decide
differently.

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

## What could go wrong

| Threat | What stands against it | Test |
|---|---|---|
| Somebody takes over the website to read the clients' files | The website's key may add an inquiry and nothing else. EspoCRM shows every user their own history, which would name everybody who wrote, so a sign-in hook closes that too. | `test_the_website_key_*` |
| The form tells a curious visitor whom the firm works for | The CRM's answer holds only what was sent. The site never says that a check found something. | `test_the_answer_does_not_tell_whom_the_firm_works_for` |
| A lawyer reads the other side's story and has to give up the matter | A possible conflict goes only to the intake manager. | `test_checks_for_a_conflict_before_a_lawyer_sees_it` |
| A lawyer looks into a colleague's matter | Roles limit lawyers to their own records, the parties of a matter included. | `test_a_lawyer_sees_*` |
| Requests get lost while the CRM is down | The queue, and a mail to the administrator after 15 minutes. | `test_requests_wait_for_a_crm_that_is_down` |
| A copy of the site's database leaks | Requests in it are encrypted with a key that is not in the database, and delivered ones are deleted after 30 days. | `test_requests_wait_for_a_crm_that_is_down`, `DeliveryRulesTest` |
| Bots flood the form | A signed token with a minimum age, a trap field, five requests in ten minutes per address. | `test_requests.py` |
| Passwords are guessed | Five tries in 15 minutes per address on the site, ten a minute in the CRM. Both see the visitor's address and not the proxy's, so nobody else is locked out. | `test_password_guessing_is_stopped`, `test_only_the_one_who_guesses_passwords_is_locked_out` |
| A hole in WordPress is used to plant code | The code is read-only, uploads are never run, the admin area cannot install anything. | `test_the_code_of_the_site_cannot_be_changed_from_inside`, `test_what_nobody_needs_is_closed` |
| The lab's certificate authority is stolen | It is only valid for names under `fictio.test`. | |

Accepted for now:

- Whoever controls the website can read the requests that wait on it and those that pass
  through it from then on.
- Staff sign in with a password alone. A second factor comes with staff access (0.3).
- Mail in the lab is neither encrypted nor protected by a password (0.2), and there are no
  backups (0.6).

## Recipes

- **A new field in the form:** add it to `Form::fields()`, `Labels`, the Ukrainian translation
  and `Submission::toInquiry()`; then to the CRM's `entityDefs/Inquiry.json`, its labels in both
  languages and the layout. `make check` names a missing translation.
- **A new practice:** `Form::PRACTICES` and `Labels` on the site, `practice-areas.json` in the
  CRM, and a page in `site/content`.
- **Another way in** (a messenger, a phone system): give it an API user of its own, a channel in
  `Inquiry`, and let it create inquiries. The conflict check, the lawyer and the time to answer
  come from the CRM.
