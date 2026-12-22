# Changelog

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
