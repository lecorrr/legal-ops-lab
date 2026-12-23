# Runbooks

- [Requests do not reach the CRM](#requests-do-not-reach-the-crm)
- [Mail does not arrive](#mail-does-not-arrive)
- [A certificate runs out](#a-certificate-runs-out)
- [Somebody joins, leaves or loses a password](#somebody-joins-leaves-or-loses-a-password)
- [The signing key has to be changed](#the-signing-key-has-to-be-changed)

The logs belong to the containers. When `make up` replaces a container, its log is gone, so keep
the logs first if you will need them:

```bash
docker compose logs --timestamps > ~/lab.log
```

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
same under Requests, with the error of each one.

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
| `User unknown in virtual mailbox table` | there is no such address | a typing mistake, or a line that is missing in `mail/accounts` |
| `This mail does not come from the domain in its From line (DMARC)` | it is forged, or the sender's firm uses a server that its own SPF record does not name | send the line from the log to the administrator of the sender. Do not make an exception: forgers would get in by the same door |
| `An attachment is a program that looks like a document` | `contract.pdf.exe` | call the sender, on a number you know. Their computer may be infected |
| `Sender address rejected: Domain not found` | the domain of the sender does not exist, or its name servers are down | wait an hour, then as for DMARC |
| `Service unavailable - try again later` | the filter is down. Nothing gets in unchecked, and the servers of the senders come back by themselves | `docker compose logs --tail 50 filter`, then `docker compose up -d --wait` |
| `status=deferred` and `/run/mail/lmtp` | the mailboxes are down | `docker compose logs --tail 50 mailboxes`, then `docker compose up -d --wait` |
| `status=deferred` and `outside` | the way out is closed. On a real server: port 25, or the recipient's server | look at the reason in brackets |

Waiting mail goes out by itself, at the latest 15 minutes after the repair. To send it at once:

```bash
docker compose exec smtp postqueue -f
```

**Our mail lands in somebody's spam folder.** Send a message to an address of your own at another
provider and read `Authentication-Results` in its headers. `spf`, `dkim` and `dmarc` all have to say
`pass`. In the lab, `make test` checks the same.

## A certificate runs out

**How you notice.** Browsers and mail programs warn, and the CRM gets no requests. Certificates live
for 160 hours and are renewed when half of that is over, so there are three days to repair whatever
stands in the way.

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

## Somebody joins, leaves or loses a password

One line in `mail/accounts` is one mailbox. After every change:

```bash
make up
```

- **Joins:** add a line. The password is then in `secrets/mail/`, in the file of that name.
- **Leaves:** delete the line, and add the name to the line of the colleague who takes over. Mail to
  the old address goes to that colleague from then on. The old mailbox stays on the disk under
  `/srv/mail`.
- **Loses the password, or typed it into a strange page:** keep the logs, then delete the file in
  `secrets/mail/`. The next `make up` makes a new password, and everybody who used the old one is
  signed out. What went out in that name is in the logs you kept:

```bash
grep sasl_username=ostap@fictio.test ~/lab.log
```

Accounts in the CRM and on the site are separate until staff access is one file (0.3).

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
