# Runbook: requests do not reach the CRM

**How you notice.** A mail to `it@fictio.test` with the subject "Звернення не доходять до CRM", sent when a
request has waited for 15 minutes. The same is in the admin area under Tools, Site Health.

**What it means for the firm.** Nothing is lost. The visitors got their thanks, and the site
keeps the requests and goes on trying. But no lawyer knows about them yet, and the time to
answer counts from the moment the CRM gets them, so tell the intake manager.

## 1. Look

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

## 2. Repair

| Last error | Cause | What to do |
|---|---|---|
| `The CRM answered 502` | the CRM is down | `docker compose logs --tail 50 crm`, then `docker compose up -d --wait` |
| `The CRM answered 401` or `403` | the CRM does not accept the site's key: somebody changed the user `website`, or 11 or more calls with a wrong key locked the site out for a minute | `docker compose up -d --wait`, which sets the key and the role again from `secrets/` |
| `The CRM answered 500` | an error inside the CRM | `docker compose exec crm sh -c 'tail -n 50 data/logs/*.log'` |
| `cURL error 28` | the CRM is too slow | `docker stats --no-stream`, then as for 502 |
| `cURL error 60` | the certificate is not from the authority the site knows, usually after `secrets/` was replaced | `docker compose up -d --wait --force-recreate edge site site-cron` |
| `The CRM answered 400` | the CRM refuses this request, usually because a field was changed there. It is not sent again on its own | read the reason in the list of requests, repair the field, then press "Send to the CRM" |

After a long outage `docker compose up -d --wait` can stop with `is unhealthy`, because it goes by
the last check. Run it once more a few seconds later.

## 3. Send what waited

The site does it on its own within 15 minutes. To send everything now:

```bash
docker compose exec site wp intake deliver --now
```

It sends up to 20 requests, and the rest follow at 20 a minute.

## 4. Check

```bash
docker compose exec site wp intake status
```

`pending 0` and no `last error`. The CRM's list of inquiries has them, newest first.
