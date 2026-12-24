# Changelog

## 0.6.2 (2026-12-24)

- On a slow phone the text of the site still jumped when its font arrived, more or less far depending on
  the font of the phone. A page now keeps the font it was drawn with. Where the site's own font comes too
  late for the first page, the next one has it. The pipeline found this: on its computer the English home
  page moved by 0.14, and Google's limit is 0.1.
- The contracts on the site had their own font only from the second page on, even on a fast line. It loads
  together with the page now.
- n8n 2.50.17 and ruff 0.17.8.

## 0.6.1 (2026-12-24)

- After a restart of the mailboxes nobody could send mail for up to a minute, when a program had tried to
  just then. Postfix gave its port for sending a pause of a minute, and now it is two seconds.
- EspoCRM drops a letter after two tries, ten seconds apart. Whatever it had to send while the mail server
  was down for longer never left: the link that confirms a subscription, the notice to a lawyer about a new
  request. The lab repeats such letters for a day.
- n8n tries again to send its letter about a flow that has stopped.
- The log of the site says when a request did not reach the CRM, and why. Until now only the admin area did.
- `make status` has the mark "…" for what has not reported yet after the first start. It was "✓" before.
- When a test fails, the output shows what in the lab complained meanwhile, and `out/failed` has everything
  the lab said.

## 0.6.0 (2026-12-24)

Uptime, copies and answers: somebody hears at once when something is down, everything can be brought back,
and colleagues get an answer from the firm's own instructions. With this the lab has every planned part.

- The watch looks at the site, the CRM, the board, the mail, the DNS and the certificates every minute. For
  the mail it sends a letter from outside and waits for it in a mailbox. The programs in the background
  have to say that they are alive. Alerts go to a group in Telegram and to a mailbox outside the firm, with
  what it means and where to begin, one for each cause.
- `https://status.fictio.test:7443` tells colleagues whether something is down for everybody, and `make
  status` tells the administrator more.
- A copy of everything every hour, encrypted, in a vault that nobody on the server can delete from. Every
  week one is restored by itself and its databases are compared. `make backup`, `make drill`, `make copies`.
- `make restore` brings everything back in about a minute, and `make sheet` writes down what is needed to do
  it on a new computer.
- The firm's instructions are in the CRM, under "База знань". The office changes them there.
- The assistant answers letters to `help@fictio.test` from these instructions, and hands on what it does not
  know. `make ask Q="…"` asks it here, and `make exam` measures it. With a language model, such as one in
  Ollama on this computer, it also answers in its own words.
- A new password in `secrets/` counts from the next `make up` on. The website and the CRM read the one of
  `admin` only when they were installed, and with a new one for its database the CRM did not start.
  `make new-secrets` changes all passwords and keys of programs, for the day after a break-in.
- `make staff` no longer stops now and then with "event system not initialized" when it closes an account
  on the board. The account was closed all the same.
- Two more guides for colleagues: the CRM, and what to do when something does not work. New runbooks: a
  server that does not answer, a full disk, copies that stand still, something deleted by mistake, a
  computer that is gone, a break-in.

After an update from 0.5.0, `make up` prints a line for `/etc/hosts` with the name `status.fictio.test`. The
new programs together take about 90 MB of memory.

## 0.5.0 (2026-12-24)

SEO and contractors: a board for the work on the website, and an audit that writes tasks and checks that
they were done.

- The board, in Vikunja, for the office, the SEO specialist and the developer from outside. Accounts
  come from `staff/people.toml` and end there, open sessions within a minute. Open cards go to a
  colleague.
- The audit opens the whole site every night, as a visitor does. For each kind of mistake it writes one
  card with the pages, the reason, what to do and a date, for the team that can repair it. When somebody
  says that a card is done, it looks again, and closes the card or says what is missing.
- A brief is a table on a card: titles, descriptions, headings, new addresses. The audit says what its
  author should look at again, among other things words that an advocate may not write, and compares the
  site with it.
- `make mistakes` puts a page full of mistakes on the site, `make audit` looks at everything at once,
  and `make week` sends the summary that the office gets in Telegram on Mondays.
- The roles `seo` and `developer` take the place of `contractor`. The developer, Максим Байда, has the
  board and nothing else.
- The panel "Пошук" in the editor: another title for the search results, next to the description. Old
  addresses lead to new ones, a line each in `site/content/redirects.txt`.
- Now and then a page took up to a minute to open. The edge opens some connections before it needs them,
  and with Linux 6.15 or newer such a connection got stuck when nobody used it for 15 seconds. The site,
  the CRM and the webmail take every connection at once now.
- The text no longer jumps when the fonts arrive on a slow phone. A test measures this and the time
  until the page can be read.
- `make up` also restarts everything when a settings file has changed that a container reads from this
  directory. Before, the old settings went on working until somebody noticed.
- The edge does not offer HTTP/3 any more, which needs UDP, and that was never open. It does not listen
  for multipath TCP either, the way in for CVE-2026-98432 on a computer whose kernel has no fix yet.
- Guides for the board and for briefs, and a runbook for a silent audit.

After an update from 0.4.1, `make up` prints a line for `/etc/hosts` with the name `tasks.fictio.test`.
Then run `make staff` once. The lab uses about 1.5 GB of memory now.

## 0.4.1 (2026-12-24)

Mail leaves the lab also while the DNS of the internet does not answer.

- When a flow fails, n8n tells the administrator by mail. It asked the DNS of the internet for the mail
  server of the lab, and with a slow answer it gave up without a word. The pipeline on GitHub noticed. The
  site, the CRM and the flows now ask a small resolver, which knows the firm's names from the zone.
- The program that listens to the bot reports after a few seconds that it works, and `make up` no longer
  waits a minute for it.
- n8n 2.50.16.

## 0.4.0 (2026-12-23)

Automation and mailings: the systems tell each other and the office what happened, and the firm has a
newsletter that people can leave.

- The news, by mail. A form on the home page and at `/pidpyska/`, a letter that asks to confirm the
  address, and a link to leave in every issue. The links open a page with a button, because mail filters
  open links before people do. The button "Unsubscribe" of Gmail and others works too. Marta writes and
  sends the issues in the CRM, and `make demo` prepares one.
- The news, in Telegram. A bot asks for consent, sends the same issue and lets go whoever presses the
  button or blocks it. What people write to it is not kept. In the lab a page in the browser stands in
  for Telegram; with the token of a real bot the same flows use the real one.
- n8n, with five flows from this repository. The office reads about a new inquiry in Telegram, and once
  more when nobody has answered it in time, without a name or the story. The administrator gets a mail
  when a flow fails. The editor opens only on this computer.
- `make connect URL=…` tells another service about new inquiries as well, and `make disconnect` stops it.
  A guide in Ukrainian builds the same flow in Make and in Zapier.
- The CRM signs its reports and repeats them for six hours. EspoCRM itself gives up when the connection is
  refused once.
- The key of a program opens exactly the calls that it needs, and only with the parameters it needs.
  EspoCRM's search finds clients by name also for those who may not read names.
- A colleague's new role counts at once, also in sessions that are open. The CRM went on with the old
  rights until the next `make up`.
- The cards of clients, contacts and leads show their matters and inquiries. The module has said so since
  0.1.0, but EspoCRM kept its own pages.
- `make up` brings new texts from the repository to pages that nobody has edited. Edited ones stay as they
  are.
- Every container has a limit of memory, so that a fault in one cannot take the whole computer with it.
  `make test` does not start when less than 3 GB are free.
- Guides for sending the news, for Make and Zapier, for a real bot, and a runbook for a silent Telegram.

After an update from 0.3.1 run `make staff` once: `news@` goes to Marta and `automation@` to Taras. The
lab uses about 1.3 GB of memory now, half of it for n8n.

## 0.3.1 (2026-12-23)

The mail server renews its certificate without throwing anybody out.

- Every renewal, about twice a week, ended all open mailboxes six seconds later. Mail programs sign
  in again by themselves, so it was easy to miss. The connections stay open now, and when somebody
  leaves, those from before a renewal are ended like all others.
- Whoever signs in at the very moment of a renewal still loses the connection, and the mail program
  tries again. The end-to-end tests do so too. Before, `make test` failed when that happened.

## 0.3.0 (2026-12-23)

Staff access: one list of people opens and closes their accounts.

- `staff/people.toml` has everybody who works for the firm, with their role, addresses, practices and
  equipment. `make staff` compares it with the accounts in the mail, in the CRM and on the website,
  shows the difference, asks, and does it.
- New colleagues find the invitations in their mailbox and choose their own passwords. EspoCRM's
  page for that lost what was typed into its second box, which is corrected here. The password that
  all demo staff shared is gone.
- When somebody leaves, every account and every open session ends in one step. A colleague gets the
  mail, may read the old mailbox, and has the open matters, clients, practices and pages.
- The CRM and the website ask for a second step at sign-in: a code by mail, or an app for those who
  prefer it.
- `make access` shows who can open what, when they were last there, and which accounts nobody put on
  the list. `make new-password NAME=ostap` ends the sessions and passwords of somebody who lost a
  laptop.
- The firm has an administrator with a name, Тарас Ліщина. `it@` is one of his addresses now. The
  account `admin` stays for days when the mail is down.
- Passwords need 12 characters. The CRM no longer tells a stranger whether an address belongs to
  somebody who works here. The website has no application passwords, which would open it without the
  second step, and says why it refuses a new password.
- The mail server keeps only hashes of the passwords of people.
- Guides in Ukrainian for the first day of a new colleague, and for choosing and setting up a computer.
- `make up` needs Python 3.12. The settings of the Python tools are in the root of the repository.

After an update from 0.2.0 the first `make up` opens the accounts on the list. Whoever had one keeps
it with its password, also the demo staff in the CRM; `make new-password` sends them an invitation
instead. What was in the mailbox `it` is in the folder "Колеги" of `taras`. No longer used are
`secrets/demo_password`, the files `it`, `site` and `crm` in `secrets/mail/`, and `tests/e2e/.venv`.

## 0.2.0 (2026-12-23)

The firm's domain: DNS, certificates and mail. `office@` on the website now reaches somebody.

- DNS: the zone of the firm is a file in the repository, with SPF, DKIM, DMARC, CAA and the
  addresses that mail programs look for. A name server answers from it, and the parts of the lab
  that depend on the domain use it.
- Certificates: every server gets its own over ACME, from an authority that calls the name back
  before it signs, and renews it while it runs. The key of the authority is no longer in the
  container that faces the visitors.
- Mail: Postfix, Dovecot and Rspamd with mailboxes for the staff, and Roundcube in the browser. Mail
  leaves with the firm's signature, and without the address of the computer it was written on.
  Forged mail and programs disguised as documents are refused with a reason, and what is only
  suspicious goes to the junk folder. Nobody can write from an address they do not read. The site
  and the CRM have accounts that can send and not read.
- `make forge` writes to a lawyer in the name of a colleague, to see it refused. `make demo` also
  brings a client's letter.
- `make up` stops the lab by itself when its network has changed, and starts everything again when a
  password or a key in `secrets/` was replaced.
- Runbooks for mail that does not arrive, for certificates, and for people who join, leave or lose a
  password.
- Mailpit moved from `mail.fictio.test` to `outside.fictio.test`, which needs a new line in
  `/etc/hosts`. `NETWORK` (the first three numbers) replaces `SUBNET` in `.env`.
- Notices about matters have a Ukrainian subject.
- With `HTTPS_PORT=443` the website no longer redirects to itself without end. The pipeline tests the
  lab on the standard ports.

## 0.1.2 (2026-12-22)

- The lab has a small network of its own and no longer uses one of the 30 that Docker keeps for
  all projects, so it starts on a computer where those have run out. To update an earlier
  version, run `make down` first; the data stays.
- The admin area of the site is in Ukrainian also while a new version of WordPress is not
  translated yet: the image takes the newest translation there is.

## 0.1.1 (2026-12-22)

- `make up` and `make test` work with Compose 2.24 and newer. On all but the latest releases they
  stopped with "has no healthcheck configured".
- `site-cron` and `crm-daemon`, which work in the background, show as unhealthy when they hang.
- Each image is built once instead of three times, and a second `make up` restarts nothing.
- `make test` builds images of its own and leaves those of the running lab alone.
- WordPress no longer asks its public directory for updates of the site's own plugin and theme,
  where somebody else could register the same names.

## 0.1.0 (2026-12-22)

The website, the CRM and the way of a request between them.

- Website: WordPress 7.2 with the code in a read-only image, a theme and 20 pages and
  articles in Ukrainian and English, language pairs, descriptions, structured data and a
  sitemap from the site's own code, addresses in Latin letters for Ukrainian titles, and a
  panel in the page editor that pairs a page with its translation.
- Request form: a block with two forms (a request and a call back) that works with and
  without its script. Requests wait encrypted on the website until the CRM has them, are sent
  again at least every 15 minutes, and are never doubled. Suspected spam waits for a decision.
  WP-CLI commands, a list for the administrator, a Site Health check, a mail when requests are
  late, and export and erasure of personal data.
- CRM: EspoCRM 10.1 with a module for inquiries, matters, their parties and practices; a
  conflict check across Ukrainian and Latin spellings; assignment by practice; a deadline in
  working hours; roles for the website, the intake manager and lawyers; and set-up from the
  repository on every start.
- Lab: Caddy with a certificate authority limited to the lab's names, MariaDB with one account
  per application, Mailpit, generated secrets, unit tests and end-to-end tests against a
  second, empty copy of the lab.
