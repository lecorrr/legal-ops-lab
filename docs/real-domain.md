# From the lab to a real domain

What changes when the firm is real. `example.com.ua` stands for its domain. The lab cannot test
most of this page, so do one step at a time and look at the result from outside. The lab has no
backups yet (0.6), and without them no real mail belongs on it.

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

## DMARC in three steps

`p=reject` on the first day also refuses the forgotten accounting program. So:

1. `v=DMARC1; p=none; rua=mailto:dmarc@example.com.ua` for two to four weeks. The reports name
   every server that writes in the firm's name.
2. Add the honest ones to SPF and DKIM, then `p=quarantine`.
3. `p=reject` when the reports show nothing of the firm's any more.

## One server for everything

- `git grep -l fictio.test` lists the files with the name of the domain.
- In `.env`: `HTTPS_PORT=443` and `HTTP_PORT=80`.
- In `compose.yaml`, `127.0.0.1:` goes from the ports of `edge`, `smtp` gets the ports 25 and 465,
  and `mailboxes` gets 993. Everything else stays closed.
- The services `dns`, `ca` and `outside` go, with the lines `dns: *dns`. The containers then ask the
  resolver of the server.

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
