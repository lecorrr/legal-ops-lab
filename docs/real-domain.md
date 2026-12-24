# From the lab to a real domain

What changes when the firm is real. `example.com.ua` stands for its domain. The lab cannot test
most of this page, so do one step at a time and look at the result from outside. Begin with
[the copies](#the-copies): as long as they are on the same computer, nothing real belongs there.

## The copies

By default the vault is a volume next to everything else. That is enough to try it out, and to bring back
what somebody has deleted. When the disk breaks, it breaks with it.

### On another disk of this computer

1. A folder for them, which belongs to the user 990, the one inside the container:

```bash
sudo install --directory --owner 990 --mode 700 /mnt/backup/fictio
```

2. Take the old copies along:

```bash
docker compose stop backup vault
```

```bash
docker run --rm --volume legal-ops-lab_vault-data:/from:ro --volume /mnt/backup/fictio:/to legal-ops-lab/backup:dev cp --archive /from/. /to
```

3. In `.env`:

```
VAULT_DIR=/mnt/backup/fictio
```

4. `make up`, then `make copies`: the old ones are in the list. Then `make sheet`, which can be written now.

Put the disk into `/etc/fstab`, so that it is there before Docker starts. When it is missing, the backup
does not begin a new vault in the empty folder. It says so, and the watch tells you.

### On another computer

Better, because a fire, a thief and a program that encrypts everything take both disks. A small one at
home or a rented one will do, with Docker, this repository and
[WireGuard](https://www.wireguard.com/quickstart/) between the two. Here `10.8.0.1` is the server, and
`10.8.0.2` the computer with the vault.

1. On the computer with the vault, copy three files from `secrets/` of the server into a folder `secrets`
   with the rights 700: `backup_key`, `vault_password` and `watch_key`. Then write a file
   `compose.override.yaml`:

```yaml
services:
  vault:
    ports: ["10.8.0.2:8000:8000"]
```

   and one line in `.env`, so that the watch hears about this vault too:

```
WATCH_URL=http://10.8.0.1:8000
```

2. Start the vault there, and nothing else:

```bash
docker compose build backup
```

```bash
docker compose up --detach --wait --no-deps vault
```

3. On the server, `compose.override.yaml` lets the vault speak to the watch:

```yaml
services:
  watch:
    ports: ["10.8.0.1:8000:8000"]
```

   and `.env` says where the copies go:

```
BACKUP_REPOSITORY=rest:http://10.8.0.2:8000/lab/
```

4. `make up`. The new vault is empty, and the backup refuses to fill an empty one without your word:

```bash
docker compose exec backup rm /work/last-copy
```

5. `make backup drill sheet`.

Whoever breaks into the server can add copies there, and neither change nor delete one. The computer with
the vault needs the key as well, because it throws old copies away, so whoever breaks into that one can
read them. Choose it accordingly.

## The watch

It runs on the same server as everything that it looks at. So it can say that the mail is down, and not that
the server is.

- **Somebody outside has to miss it.** Make a check at [healthchecks.io](https://healthchecks.io/), which is
  free for 20 of them, with a period of one minute and a grace time of five. Put its address into `.env` as
  `HEARTBEAT_URL`. The watch calls there every minute, and when it stops calling you get a mail.
- **The alerts** go to a group in Telegram and to an address outside the firm, because a server that is down
  cannot send them to itself:

```
TELEGRAM_ALERT_CHAT=-1009876543210
ALERT_EMAIL=you@gmail.com
ALERT_SMTP=gmail-smtp-in.l.google.com:25
```

  `ALERT_SMTP` is the server that takes the mail for that address, the `MX` record of its domain. The port
  25 has to be open for it, and at home it often is not. Then Telegram has to do.
- `status.example.com.ua` has a line of its own in the SPF record, because the watch writes to the firm from
  there, as any stranger would.
- The page for colleagues is behind the same Caddy as the site. When Caddy is down, it is down as well, and
  the alert comes all the same.
- Everything else about a check is in `watch/checks.toml`: what is looked at, what it means when it fails,
  and where to begin.

## The DNS

The lab runs a name server of its own. A real domain has one already, at the registrar, the hoster
or Cloudflare, and most of them import a zone file like `dns/zones/fictio.test.zone`.

1. Export the records that are there now and keep the file. It is the way back.
2. Look for services that nobody remembers: a mailing service, an accounting program, the old site.
   Each of them sends mail or answers under some name of the domain.
3. Lower the TTL of what will change to 300 seconds, a day before. Otherwise the old answers live
   on in other people's servers.
4. Change the records and look at them from outside:

```bash
dig +short example.com.ua MX @1.1.1.1
```

## Mail at Google Workspace or Microsoft 365

What most small firms use. The mailboxes are theirs then, and the records are still yours. One
domain has one SPF record, so programs that also send go into the same line.

| Record | Google Workspace | Microsoft 365 |
|---|---|---|
| `MX` | `1 smtp.google.com` | shown in the admin center under Domains |
| `TXT` (SPF) | `v=spf1 include:_spf.google.com ~all` | `v=spf1 include:spf.protection.outlook.com -all` |
| DKIM | `google._domainkey`, a `TXT` record. The key is made in the Admin console, and signing has to be switched on there | `selector1._domainkey` and `selector2._domainkey`, two `CNAME` records shown in the Defender portal |
| `_dmarc` | the same as in the lab | the same as in the lab |

The website and the CRM have to send as well, each with an account of its own:

- **Google:** over `smtp.gmail.com`, port 465, with an app password.
- **Microsoft:** passwords for programs that send are off by default from the end of December 2026.
  An administrator can switch them on again until Microsoft removes them, on a date it wants to
  name in the second half of 2027. Then a program needs OAuth, or a mailing service.

Sources: Google on [MX](https://support.google.com/a/answer/61158),
[SPF](https://support.google.com/a/answer/33786) and
[programs that send](https://support.google.com/a/answer/176600), Microsoft on
[DKIM](https://learn.microsoft.com/en-us/defender-office-365/email-authentication-dkim-configure)
and on the
[end of passwords](https://techcommunity.microsoft.com/blog/exchange/updated-exchange-online-smtp-auth-basic-authentication-deprecation-timeline/4489835).

The mailboxes of the staff are made in the admin console there, so `make staff` cannot open them.
Until somebody writes a class for Google's Directory API or for Microsoft Graph, take `Mail()` out of
`SYSTEMS` in `staff/systems.py`, and open a new mailbox by hand before `make staff` sends the
invitations to it. Require the second step there for everybody: whoever reads a mailbox can ask for
a new password everywhere else.

## Mail on a server of one's own

- The server needs a fixed address with port 25 open in both directions, and a name for that
  address (a `PTR` record, set by the hoster) that is the same as `myhostname` in
  `mail/postfix/main.cf`. Without the name most of the world refuses its mail.
- Look the address up in the block lists before you pay for the server. A cheap one has often
  belonged to a spammer.
- Delete `relayhost` in `mail/postfix/main.cf`. From then on mail leaves for the internet.
- Switch on the checks that `mail/Dockerfile` switches off. They need Redis and lists from the
  internet, and without them a real server drowns in spam.

## The news by mail

- Gmail and Yahoo want a signature, a DMARC record and a button to leave from everybody who sends them
  thousands of letters a day. All three are there from the first one. Look at a letter in an address of
  your own at Gmail: "Unsubscribe" has to appear next to the sender.
- Begin with those who read you most, a few dozen letters a day, and let it grow over weeks. A new server
  that sends 500 letters on its first day is a spammer to everybody.
- Letters that a firm sends itself and its news share one good name. If the list grows beyond some
  thousands, send the news from a name of its own, such as `news.example.com.ua`, or through a mailing
  service. Then a bad day of the news does not stop the letters of the lawyers.
- The links in old letters lead to the CRM as long as its mailings exist. Take them along when the CRM
  moves.

## A real bot

1. Write `/newbot` to [@BotFather](https://t.me/BotFather) and put the token into
   `secrets/telegram_token`.
2. Add the bot to the group of the office and write `/start` there. The number of the group is
   `chat.id` in the answer of `https://api.telegram.org/bot…/getUpdates`, a negative number.
3. In `.env`:

```
TELEGRAM_API=https://api.telegram.org
TELEGRAM_OFFICE_CHAT=-1001234567890
TELEGRAM_BOT_URL=https://t.me/your_bot
```

4. `make up`. The stand-in goes on running and nobody talks to it.

Everything works from a computer at home, because the lab asks Telegram and not the other way round.
Whoever is in the group sees the number, the practice and the deadline of every request, so look who is
in it when somebody leaves the firm. `make staff` does not know about Telegram.

## Search engines

- Add the site to [Search Console](https://support.google.com/webmasters/answer/34592) as a property of
  the type "Domain". Google gives a `TXT` record for the zone, and the property then covers every name
  and language. Hand in `https://www.example.com.ua/wp-sitemap.xml` there.
- The SEO specialist gets [a role of "Full"](https://support.google.com/webmasters/answer/7687615) there
  with an account of their own, and the firm stays the owner. `make staff` does not know about it, so
  take it away by hand on the last day.
- A site that replaces another one inherits its addresses. Export the pages with visitors from the old
  property, write them into a table with the columns `Сторінка` and `Переадресація на`, and attach it to
  a card for the developer. The audit says when every one of them leads somewhere.
- The page with the mistakes (`make mistakes`) belongs to the lab. Do not put it on a real site.

## The developer

- Protect the branch `main` on GitHub: changes come as pull requests, with a green pipeline and a
  review. Then nobody puts anything on the server that nobody else has read.
- Pull requests from outside get no secrets from GitHub, and this pipeline needs none.

## HTTP/3

The edge speaks HTTP/1.1 and HTTP/2, because HTTP/3 needs UDP and the lab opens only TCP. On a server
open the port 443 for UDP as well (`443:443/udp` in the ports of `edge`) and delete the lines `servers`
and `protocols` in `edge/Caddyfile`. Phones on a bad connection gain most.

## DMARC in three steps

`p=reject` on the first day also refuses the forgotten accounting program. So:

1. `v=DMARC1; p=none; rua=mailto:dmarc@example.com.ua` for two to four weeks. The reports name
   every server that writes in the firm's name.
2. Add the honest ones to SPF and DKIM, then `p=quarantine`.
3. `p=reject` when the reports show nothing of the firm's any more.

## One server for everything

- The kernel first. [CVE-2026-98432](https://ubuntu.com/security/CVE-2026-98432) can let a stranger take
  over a server through an open port. Ubuntu 26.04 has the fix in `7.0.0-43` and 24.04 in `6.8.0-149`.
  `uname -r` says what is running, and a server that was updated runs the old one until it is restarted.
- `git grep -l fictio.test` lists the files with the name of the domain.
- In `.env`: `HTTPS_PORT=443` and `HTTP_PORT=80`.
- In `compose.yaml`, `127.0.0.1:` goes from the ports of `edge`, `smtp` gets the ports 25 and 465,
  and `mailboxes` gets 993. Everything else stays closed.
- The services `dns`, `ca` and `outside` go, with the lines `dns: *dns`. The containers then ask the
  resolver of the server. `DNS_SERVER` of `watch` gets the address of the name server that has the zone.

## Certificates

- In `compose.yaml` set `CERT_DIRECTORY` to `https://acme-v02.api.letsencrypt.org/directory`. The
  edge and the mail server then ask Let's Encrypt.
- Put the [root certificates of Let's Encrypt](https://letsencrypt.org/certificates/) into
  `secrets/ca.crt`. The site, the CRM and the webmail trust whoever is in that file.
- Let's Encrypt gives the same name five certificates a week and then makes it wait. So keep them in
  volumes instead of memory: `/data` of `edge`, and `/run/certbot` of `smtp` and `mailboxes`. What
  is still good is used again after a restart.
- It looks at port 80 of every name it signs for. On one server the edge has that port, and has to
  hand the question over to the mail server. This goes into `edge/Caddyfile`:

```
http://smtp.example.com.ua {
	reverse_proxy smtp:80
}

http://imap.example.com.ua {
	reverse_proxy mailboxes:80
}
```

- `CAA 0 issue "letsencrypt.org"` in the zone keeps every other authority away.
