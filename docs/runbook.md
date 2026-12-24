# Runbooks

An alert in the group "Fictio: техніка" and in the mailbox outside the firm says what does not work, what
that means, and which of these chapters helps. Everything at once, with the reason:

```bash
make status
```

- [A server does not answer](#a-server-does-not-answer)
- [Requests do not reach the CRM](#requests-do-not-reach-the-crm)
- [Mail does not arrive](#mail-does-not-arrive)
- [Telegram is silent](#telegram-is-silent)
- [An issue of the news has to be stopped](#an-issue-of-the-news-has-to-be-stopped)
- [The audit of the site is silent, or wrong](#the-audit-of-the-site-is-silent-or-wrong)
- [The assistant is silent, or wrong](#the-assistant-is-silent-or-wrong)
- [A certificate runs out](#a-certificate-runs-out)
- [The disk is full](#the-disk-is-full)
- [Backups stand still](#backups-stand-still)
- [Something was deleted by mistake](#something-was-deleted-by-mistake)
- [Everything has to go back, or the computer is gone](#everything-has-to-go-back-or-the-computer-is-gone)
- [Somebody has broken in](#somebody-has-broken-in)
- [Somebody joins, leaves or loses a password](#somebody-joins-leaves-or-loses-a-password)
- [The signing key has to be changed](#the-signing-key-has-to-be-changed)

The logs belong to the containers. When `make up` replaces a container, its log is gone, so keep
the logs first if you will need them:

```bash
docker compose logs --timestamps > ~/lab.log
```

## A server does not answer

**How you notice.** An alert, a red line on `https://status.fictio.test:7443`, or a colleague who calls. Three
failures in a row count, so an alert comes two to three minutes after the fault. When something is down
because of something else, the alert names the cause, and the rest under "Через це також".

**What it means for the firm.** The alert says it. While the site is down, new clients go elsewhere, so it
comes first. Requests that were sent before are safe.

### Look

```bash
docker compose ps --all
```

Then the log of the one that is not `healthy`. The alert has this command with the right name:

```bash
docker compose logs --tail 50 site db
```

### Repair

| What you see | Cause | What to do |
|---|---|---|
| nothing at all, or `Exited` everywhere | the computer was switched off in the middle of something, or somebody ran `make down` | `make up` |
| `Restarting` | the program ends right after its start | the last lines of its log say why. Most of the time a file in `secrets/` or `.env` was changed: `make up` |
| `Exited (137)` | it needed more memory than it may have | `docker compose up -d --wait`. When it happens again, raise its `mem_limit` in `compose.yaml` |
| `unhealthy` | it runs and does not answer | `docker compose restart`, with its name |
| everything `healthy`, and the page is still red | the way in: `edge`, a certificate or a name | `docker compose logs --tail 50 edge`, then [a certificate](#a-certificate-runs-out) |
| `db` is not `healthy`, and the site, the CRM and the board are red | the disk is full, or the database was cut off in the middle of writing | [the disk](#the-disk-is-full). When it says `corrupt`, [go back to a copy](#everything-has-to-go-back-or-the-computer-is-gone) |

When it is not one of these and people are waiting, start it anew and look for the cause afterwards, in
the log that you have kept:

```bash
docker compose up -d --wait --force-recreate site
```

**Before work on the server** switch the alerts off, so that nobody learns to ignore them. `make up`
switches them on again:

```bash
docker compose stop watch
```

**When the watch itself is gone** nobody here can tell. That is what `HEARTBEAT_URL` is for, see
[docs/real-domain.md](real-domain.md#the-watch).

## Requests do not reach the CRM

**How you notice.** A mail to `it@fictio.test` with the subject "Звернення не доходять до CRM",
sent when a request has waited for 15 minutes. The same is in the admin area under Tools, Site
Health.

**What it means for the firm.** Nothing is lost. The visitors got their thanks, and the site
keeps the requests and goes on trying. But no lawyer knows about them yet, and the time to
answer counts from the moment the CRM gets them, so tell the intake manager.

### Look

```bash
docker compose ps
```

```bash
docker compose exec site wp intake status
```

The second command prints how many requests wait and the last error. The admin area shows the
same under Requests, with the error of each one. Every try that failed is also in the log:
`docker compose logs --since 1h site site-cron | grep "failed to reach the CRM"`.

`site-cron` is the container that sends what waits. If the first command shows it as
`unhealthy`, it has not finished a round for ten minutes. Read
`docker compose logs --tail 50 site-cron`, then run `docker compose restart site-cron`.

### Repair

| Last error | Cause | What to do |
|---|---|---|
| `The CRM answered 502` | the CRM is down | `docker compose logs --tail 50 crm`, then `docker compose up -d --wait` |
| `The CRM answered 401` or `403` | the CRM does not accept the site's key: somebody changed the user `website`, or 11 or more calls with a wrong key locked the site out for a minute | `docker compose up -d --wait`, which sets the key and the role again from `secrets/` |
| `The CRM answered 500` | an error inside the CRM | `docker compose exec crm sh -c 'tail -n 50 data/logs/*.log'` |
| `cURL error 28` | the CRM is too slow | `docker stats --no-stream`, then as for 502 |
| `cURL error 60` | the certificate is not from the authority the site knows, usually after `secrets/` was replaced | `make up`. It starts everything again when a file in `secrets/` has changed |
| `The CRM answered 400` | the CRM refuses this request, usually because a field was changed there. It is not sent again on its own | read the reason in the list of requests, repair the field, then press "Send to the CRM" |

After a long outage `docker compose up -d --wait` can stop with `is unhealthy`, because it goes by
the last check. Run it once more a few seconds later.

### Send what waited

The site does it on its own within 15 minutes. To send everything now:

```bash
docker compose exec site wp intake deliver --now
```

It sends up to 20 requests, and the rest follow at 20 a minute.

### Check

```bash
docker compose exec site wp intake status
```

`pending 0` and no `last error`. The CRM's list of inquiries has them, newest first.

## Mail does not arrive

**What it means for the firm.** Mail is seldom lost. It waits on one of the two servers, or it was
refused and the sender knows why, or it is in the folder "Спам". Ask for the address of the sender
and the time, and find out which of the three it is.

### Look

What waits here, and for what:

```bash
docker compose exec smtp postqueue -p
```

What came from one person:

```bash
docker compose logs --since 24h smtp | grep anna@klient.test
```

`reject` means that it was refused, and the line says why. Every other message has a number, such as
`92D4C17099C`, and what became of it is under that number:

```bash
docker compose logs --since 24h smtp | grep 92D4C17099C
```

`status=sent` with `Saved` means that it is in the mailbox, and `status=deferred` that it waits.
What the checks found is in the log of the filter:

```bash
docker compose logs --since 24h filter | grep anna@klient.test
```

### Repair

| What the log says | Cause | What to do |
|---|---|---|
| nothing about the sender | the mail never came here | `docker compose exec dns drill @127.0.0.1 fictio.test MX` shows whether the domain still leads here. If it does, the sender has to look on their side |
| `User unknown in virtual mailbox table` | there is no such address | a typing mistake, or an address that nobody has in `staff/people.toml` |
| `This mail does not come from the domain in its From line (DMARC)` | it is forged, or the sender's firm uses a server that its own SPF record does not name | send the line from the log to the administrator of the sender. Do not make an exception: forgers would get in by the same door |
| `An attachment is a program that looks like a document` | `contract.pdf.exe` | call the sender, on a number you know. Their computer may be infected |
| `Sender address rejected: Domain not found` | the domain of the sender does not exist, or its name servers are down | wait an hour, then as for DMARC |
| `Service unavailable - try again later` | the filter is down. Nothing gets in unchecked, and the servers of the senders come back by themselves | `docker compose logs --tail 50 filter`, then `docker compose up -d --wait` |
| `no SASL authentication mechanisms` | the mailboxes are down, and without them nobody can sign in to send | `docker compose logs --tail 50 mailboxes`, then `docker compose up -d --wait` |
| `status=deferred` and `/run/mail/lmtp` | the mailboxes are down | `docker compose logs --tail 50 mailboxes`, then `docker compose up -d --wait` |
| `status=deferred` and `outside` | the way out is closed. On a real server: port 25, or the recipient's server | look at the reason in brackets |

Waiting mail goes out by itself, at the latest 15 minutes after the repair. What the CRM could not hand
over waits in the CRM, which goes on trying for a day. To send what waits here at once:

```bash
docker compose exec smtp postqueue -f
```

**Our mail lands in somebody's spam folder.** Send a message to an address of your own at another
provider and read `Authentication-Results` in its headers. `spf`, `dkim` and `dmarc` all have to say
`pass`. In the lab, `make test` checks the same.

## Telegram is silent

**How you notice.** A mail to `it@fictio.test` with the subject "Автоматизація зупинилася" and the name of
the flow. The same fault is told once an hour. When n8n itself is down there is no mail, and the group
of the office stays empty.

**What it means for the firm.** No request is lost and every lawyer gets their mail, because the CRM sends
that itself. But nobody is reminded of requests that wait too long, and an issue of the news may stop
half way.

### Look

```bash
docker compose ps automation telegram-updates
```

```bash
docker compose logs --since 1h automation telegram-updates
```

What failed, and at which step: `http://localhost:7678`, as `it@fictio.test` with the password in
`secrets/automation_password`. Open the flow and then "Executions". Runs that went well are not kept,
and neither are those of "Readers in Telegram", because there are names in them.

### Repair

The mail names the step ("Де") and the reason ("Чому").

| Step and reason | Cause | What to do |
|---|---|---|
| "Does Telegram answer?", `connection cannot be established` | Telegram cannot be reached | in the lab `docker compose up -d --wait telegram`. The real one is down or blocked: wait. Nothing was sent, and it goes on by itself |
| the same step, `chat not found` or `bot was kicked` | the bot is no longer in the group of the office | add it again. A group that has become a supergroup has a new number: `TELEGRAM_OFFICE_CHAT` |
| the same step, `Unauthorized` | somebody has made a new token for the bot | put it into `secrets/telegram_token`, then `make up` |
| "Ask the CRM" or "Take the next readers", `401` or `403` | the user `automation` was changed in the CRM | `make up`, which restores the user, its role and its key |
| the same steps, `502` | the CRM is down | `docker compose logs --tail 50 crm`, then `docker compose up -d --wait` |
| "Report the fault", with a number of readers | Telegram failed while an issue was going out | these readers miss this issue. When there are many, send it again as a new campaign, and say so in its first line |
| nothing by mail, but `Telegram answered 409` in the log of `telegram-updates` | something else asks for the messages of the same bot, such as a scenario in Make | give it a bot of its own |

Reports that the CRM could not deliver are repeated for six hours. What people have written to the bot
waits at Telegram for a day.

A flow that somebody has broken in the editor is repaired by the repository. This throws away what was
changed there by hand:

```bash
docker compose exec automation rm /home/node/.n8n/applied
```

```bash
docker compose restart automation
```

## An issue of the news has to be stopped

Set the status of the campaign to "Неактивна". Letters and messages that have not left yet stay where they
are; what has left cannot be called back. Letters go out in groups of 20 every five minutes, and
messages in groups of 25 every minute, so there is time to stop the rest.

When the CRM cannot be reached and letters must not leave:

```bash
docker compose stop crm-daemon automation
```

After the repair, set the status first and then start both again with `make up`.

## The audit of the site is silent, or wrong

**How you notice.** Somebody has moved a card to "На перевірці", and nothing happens for more than two
minutes. Or there was no summary of the week in Telegram on Monday.

**What it means for the firm.** The site works, and so does the board. Nobody checks meanwhile what is
said to be done, so tell the contractors to leave their cards where they are.

### Look

```bash
docker compose ps audit tasks
```

```bash
docker compose logs --tail 50 audit
```

`audit` is `unhealthy` when it has not finished a round for ten minutes.

### Repair

| What the log says | Cause | What to do |
|---|---|---|
| `The site has trouble, so nothing was looked at` | a page answers with an error, or does not answer at all | open the address from the log. `docker compose logs --tail 50 site`, then `docker compose up -d --wait`. The audit goes on by itself |
| `The board has no На перевірці`, or another column | somebody gave it another name or deleted it | `make up` |
| the same, with all four columns | an administrator has deleted the board | any administrator finds it in "Кошик" on the left for 30 days, and brings it back with everything on it. Do that before `make up`, which would begin an empty one |
| `The task manager does not answer: 412`, `This account is locked` | somebody has guessed at the password of the account `audit` | `make up`, which opens it again |
| `The task manager does not answer`, anything else | `tasks` is down | `docker compose logs --tail 50 tasks`, then `docker compose up -d --wait` |

Then look at everything at once, and do not wait for the night:

```bash
make audit
```

**It finds a mistake where there is none.** Write the address under `except` in the section of that rule
in `tasks/audit/rules.toml`, with the reason behind it, and run `make up`. The card closes at the next
look. A limit that does not fit the site, such as the weight of a page, is at the top of the same file.

**Somebody has deleted a card.** It is in "Кошик" for 30 days. When it was one of the audit's and the
mistake is still there, the audit writes a new one next night.

**Somebody got no invitation to the board, or it has run out.** "Поновити пароль?" on the sign-in page
sends another one. So does `make new-password NAME=olena`.

## The assistant is silent, or wrong

**How you notice.** An alert "Помічник", or a colleague who wrote to `help@fictio.test` and has no answer
after a minute. Or a letter that says "він не допоміг".

**What it means for the firm.** Nobody loses anything. Letters wait in the mailbox and are answered after
the repair, and the same instructions are in the CRM under "База знань". Tell colleagues to call
meanwhile.

### Look

```bash
docker compose logs --tail 50 assistant
```

It says which section it has found, and never what somebody has asked.

### Repair

| What the log says | Cause | What to do |
|---|---|---|
| `HTTP Error 401` or `403` | the user `assistant` was changed in the CRM | `make up`, which restores the user, its role and its key |
| `HTTP Error 502`, `Connection refused` | the CRM or the mail is down | there is an alert about it, repair that first. The assistant goes on by itself |
| `AUTHENTICATIONFAILED` | the password of the mailbox `help` is not the one in `secrets/` | `make up` |
| `does not help, the search answers alone` | the language model is away, too slow, or says things that are not in the instructions. The sentence goes on with the reason | `ollama ps` on this computer, `docker compose ps door`. Until then the instructions answer in their own words |
| `too many letters from` | a program answers the answers | look into the mailbox of that person. After an hour the assistant listens again |

**It answers with the wrong section.** Ask the same here:

```bash
make ask Q="куди зникають листи від клієнтів"
```

Most of the time the instruction does not have the words that people use. Write them into the article in
the CRM, into the heading if you can, and ask again: a change counts at once. When a word means the same
in every instruction, it belongs into `assistant/words.toml`. Put the question into
`assistant/questions.toml` under `tuning`, with the section that answers it, and look whether anything
else got worse:

```bash
make exam
```

**It does not know something that is written down.** Only published articles count: "Статус" has to be
"Опубліковано".

**An article is wrong.** The office changes it in the CRM. From then on `make up` leaves this article
alone, also when its file in `docs/uk` changes.

## A certificate runs out

**How you notice.** An alert "Сертифікати", two days before anybody else can notice. After that browsers
and mail programs warn, and the CRM gets no requests. Certificates live for 160 hours and are renewed when
half of that is over, so there are three days to repair whatever stands in the way.

### Look

```bash
docker compose logs --since 96h smtp mailboxes | grep with-certificate
```

```bash
docker compose logs --since 96h edge | grep -E '"tls.(obtain|renew)"' | tail
```

### Repair

| What the log says | Cause | What to do |
|---|---|---|
| `was not renewed`, and `ca` is not running | the authority is down | `docker compose logs --tail 50 ca`, then `docker compose up -d --wait`. The next try is within an hour |
| `was not renewed`, and `ca` is running | the authority calls the name back on port 80 and reaches somebody else | compare the record in `dns/zones/fictio.test.zone` with the address in `compose.yaml` |
| `certificate signed by unknown authority` | `secrets/ca.crt` was replaced, and some containers still have the old one | `make up` |

Do not restart a server while the authority is down. The certificate it has is good until its date,
and after a restart it has none. When `docker compose ps ca` says `healthy` again, a restart is the
short way to a new one:

```bash
docker compose restart smtp mailboxes
```

## The disk is full

**How you notice.** An alert "Місце на диску": less than 3 GB is free. `DISK_LEAST_GB` in `.env` sets
another limit.

**What it means for the firm.** Nothing yet. At zero the databases stop, and the mail server sends letters
back to wait where they came from.

### Look

```bash
df -h /var/lib/docker
```

```bash
docker system df
```

### Repair

In this order. What every image was built from, when it is older than a week:

```bash
docker builder prune --filter until=168h
```

Images that nothing uses any more, such as those of older versions of the lab:

```bash
docker image prune
```

Then whatever else lies on the disk. When the copies are what is large, put them on
[a disk of their own](real-domain.md#the-copies).

**Never** `docker volume prune --all` or `docker system prune --volumes`. While the lab is stopped nothing
uses its volumes, and they are the CRM, the mail and the copies.

## Backups stand still

**How you notice.** An alert "Резервні копії" (the last copy is older than three hours, or one failed),
"Пробне відновлення" (a copy could not be restored) or "Сховище копій" (the vault does not throw old
copies away).

**What it means for the firm.** Everything works. But whatever has come since the last copy is gone if the
disk fails now, so repair it today.

### Look

```bash
docker compose logs --tail 50 backup vault
```

```bash
make copies
```

### Repair

| What the alert or the log says | Cause | What to do |
|---|---|---|
| `сховище порожнє, хоча копії вже були` | the disk with the copies is not there. Docker has made an empty folder in its place | mount the disk, then `docker compose restart vault` and `make backup`. When the vault is new on purpose: `docker compose exec backup rm /work/last-copy`, then `make backup` |
| `треба … вільного місця` | to try a copy out takes three times its size | [the disk](#the-disk-is-full) |
| `Access denied for user 'backup'` | the database has another password for the backup than `secrets/` | `make up` |
| `wrong password or no key found` | `secrets/backup_key` is not the key of these copies | the right one is on the recovery sheet |
| `401 Unauthorized` | the same about `secrets/vault_password` | as above, then `make up` |
| `має дату …, а надійшла іншого дня` | the clock of this computer was wrong, or somebody with the key of the backup wants the vault to throw good copies away | `make copies`. If you cannot explain the date, change all passwords, because whoever did this can read them. To take the wrong one out: `docker compose exec vault restic forget 1a2b3c4d`, then `docker compose exec vault python3 -m backup.vault clean` |
| `база … після відновлення не така, як була` | the copy of a database is damaged | `make backup`, then `make drill`. When it stays like that, look for damage in the database itself, with the command below |

Try it out, and do not wait for next week:

```bash
make backup drill
```

Whether the databases are in order. Every line has to end with `OK`:

```bash
docker compose exec db sh -c 'MYSQL_PWD=$(cat /run/secrets/db_root_password) mariadb-check --user=root --all-databases'
```

## Something was deleted by mistake

Look where people throw things away first. That is quicker than a copy, and nothing else goes back in
time with it.

| What | Where it is |
|---|---|
| a letter | the folder "Кошик", until somebody empties it |
| a client, a matter or an inquiry in the CRM | sign in as `admin` and open the old address of the card, which is in the letter about it or in the history of the browser. Under "…" there is "Відновити", for two months |
| a page of the site, or what was on it last week | Trash in the list of pages for 30 days, and Revisions in the editor |
| a card on the board | "Кошик" on the left, for 30 days |
| a flow that somebody has changed in n8n | this repository, see [Telegram is silent](#telegram-is-silent) |

Everything else is in the copies: one for every hour of the last two days, one for every day of the last
30, and one for every month of a year. `make copies` lists them.

**One letter,** here from the mailbox of `ostap`. Take the mailbox out of the copy. `latest` is the newest
one, and any other from the list will do:

```bash
docker compose exec backup python3 -m backup restic restore latest --include /data/mailboxes/ostap --target /work/found
```

Look for the address of the sender:

```bash
docker compose exec backup grep -rl anna@klient.test /work/found
```

Put the file back where it was, the long name in quotes. A second later it is in the mailbox:

```bash
docker compose run --rm restore cp --archive "/work/found/data/mailboxes/ostap/mail/cur/NAME" /data/mailboxes/ostap/mail/cur/
```

```bash
docker compose exec backup rm -r /work/found
```

**What a card in the CRM said yesterday.** The databases are in the copies as text, with a line for each
record. The other two are `site.sql` and `tasks.sql`:

```bash
docker compose exec backup python3 -m backup restic dump latest /work/dumps/crm.sql | grep R-00006
```

Write it into the card again by hand. A single record cannot be put back into a database without the
others that belong to it.

## Everything has to go back, or the computer is gone

After a broken disk, a damaged database, or a program that encrypts files. It takes a minute or two and
loses what came after the copy, at most an hour.

**On this computer.** `make restore` takes the newest copy, and `make copies` lists the others:

```bash
make restore COPY=1a2b3c4d
```

It fetches the copy and tries it out first, and only then asks. If you answer "y", it makes one last copy
of what is there now, so that you can come back. The website, the CRM, the board, the mail, the flows and
all passwords are then those of that moment. Tell colleagues: whoever has got a new password since then
needs the old one, and letters that came since then are only in the last copy.

**On a new computer** you need Docker, `make`, git, Python and the recovery sheet. The sheet says every
step. Without it nobody opens the copies, and nobody can help. So write it now, print it or put it into a
password manager, and delete the file:

```bash
make sheet
```

It refuses while the copies are only on this computer, because they would be gone with it.
[docs/real-domain.md](real-domain.md#the-copies) says how to put them somewhere else.

Your old settings are in the copies too. A new computer already has a `.env` that says where the vault is,
so the old one is put into `out/env-of-the-copy`. Take over what is missing, and run `make up`.

## Somebody has broken in

**How you notice.** Letters that nobody has written, an account that is on no list, an alert about a copy
with a wrong date, or a colleague who typed a password into a strange page. For that last one the chapter
about [people](#somebody-joins-leaves-or-loses-a-password) is enough.

**What it means for the firm.** Clients' files may be in strange hands. Whom to tell, and by when, is for the
partners to decide, today and with the law in front of them. Give them facts: what was open, since when, and
how you know.

1. Keep what shows what happened, on another disk:

```bash
docker compose logs --timestamps > ~/lab.log
```

2. Close the door. Colleagues work without the systems until you are done:

```bash
make down
```

3. Find out how it was done and when it began. Without the first, the same happens again tomorrow. If you
   do not know whether the computer itself was taken over, install it anew.
4. [Go back](#everything-has-to-go-back-or-the-computer-is-gone) to a copy from before that day, never to
   the newest one. Skip this when nothing was changed.
5. Everything in `secrets/` counts as known now. New passwords and keys for all programs, and for `admin`:

```bash
make new-secrets
```

6. New passwords for people, and an end to every open session. The same for each of them:

```bash
make new-password NAME=ostap
```

7. Look at who has an account, and who should not:

```bash
make access
```

What `make new-secrets` leaves alone, because something was written with it that has to stay readable:

| In `secrets/` | How to change it |
|---|---|
| `backup_key`, `vault_password` | the copies are encrypted with it. After `make down` delete both files and give the vault an empty folder. Then `make up`, `docker compose exec backup rm /work/last-copy`, `make backup` and `make sheet`. Keep the old sheet as long as you may need the old copies |
| `telegram_token` | `/revoke` at [@BotFather](https://t.me/BotFather), the new one into the file, `make up` |
| `dkim.key` | [its own chapter](#the-signing-key-has-to-be-changed) |
| `automation_key` | n8n keeps the keys to the other systems with it. After `make down`: `docker volume rm legal-ops-lab_automation-data`, delete the file, `make up`. The flows come back from this repository |
| `site_salt` | when `docker compose exec site wp intake status` says `pending 0`: delete the file, `make up`. The site cannot show the text of older requests any more, and the CRM has them |
| `news_key` | the links to leave in every old letter would stop working, and all it opens is leaving for somebody else. Leave it |
| `db_root_password` | it opens the databases only from inside the lab. MariaDB gets a new one with `ALTER USER`, for `root@localhost` and for `root@'%'`, and the file has to say the same |

## Somebody joins, leaves or loses a password

`staff/people.toml` says who works here and what they may open. After every change:

```bash
make staff
```

It shows what will change, asks, and does it in the mail, the CRM, on the website and on the board. When
one of them does not answer, nothing is changed. When it fails in the middle, it says where. Run it
again after the repair: it compares anew and does only what is still missing.

- **Joins:** a new section at the end of the list. At the end `make staff` says where the password of
  the mailbox is. Tell it to its owner in person or by phone, and then delete the file: the mail
  server does not need it. Everything else is in the mailbox and in
  [docs/uk/pershyi-den.md](uk/pershyi-den.md).
- **Leaves:** two lines in the section, `leaves` with the first day without access and `successor`. On
  that day `make staff` closes everything at once, with the sessions that are open. The successor
  gets the mail that comes from then on, can read the old mailbox in the folder "Колеги", and has the
  open matters, clients and new requests. Finished matters keep their lawyer, and the intake manager
  sees them. The section stays in the list, because the address still has to lead somewhere.
- **Comes from outside,** a developer or an agency: a section with an `email` of their own instead of
  `addresses`, the role `developer` or `seo`, and `leaves` from the first day on. The invitations go to
  that email, and [docs/uk/zavdannia.md](uk/zavdannia.md) says how to begin. Until the day comes,
  `successor` may be missing. With one, the open cards go to that person, and without they wait for the
  next one of the team.
- **Comes back:** take the two lines out.
- **Gets another role:** change `role`. What the new role does not open is closed.
- **Forgot the password of the CRM, the website or the board:** no work for you. "Забули пароль?" on the
  sign-in page sends a link, and on the board "Поновити пароль?" does.
- **Forgot the password of the mailbox, lost the phone or the computer, or typed a password into a
  strange page:** keep the logs, and then end everything at once:

```bash
make new-password NAME=ostap
```

What went out in that name is in the logs you kept:

```bash
grep sasl_username=ostap@fictio.test ~/lab.log
```

Who can open what, when they were last there, and who has an account and is not on the list:

```bash
make access
```

Look at it once a month. An account that nobody listed was made by hand in the admin area. Put its
owner on the list, or answer "y" to `make staff` and it is closed.

The list knows the day when somebody leaves, and a server can act on it without you. This line in
its crontab does so every morning, and cron sends you what it did. It never closes an account of
somebody who is not on the list:

```
5 0 * * * cd /srv/legal-ops-lab && python3 -m staff apply --yes | grep -v "as the list says"
```

### Nobody can sign in because the mail is down

The codes come by mail. While it is away, the account `admin` opens the CRM and the website with its
password alone, from `secrets/crm_admin_password` and `secrets/site_admin_password`. Use it for that
and nothing else: what `admin` does has no name on it.

## The signing key has to be changed

Once a year, or at once when somebody may have read `secrets/dkim.key`.

1. Delete `secrets/dkim.key`.
2. Write `s2` instead of `s1` in `dns/zones/fictio.test.zone` and in
   `mail/rspamd/local.d/dkim_signing.conf`.
3. `make up`

Mail that is still on its way was signed with the old key. When there is no hurry, copy the old
record with its key into the zone first, under its old name, and delete it a week later:

```bash
docker compose exec dns drill -Q @127.0.0.1 s1._domainkey.fictio.test TXT
```
