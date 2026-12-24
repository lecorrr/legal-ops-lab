# One entry point for the lab and its checks. Run it from the repository root.
SHELL := /bin/bash
.SHELLFLAGS := -euo pipefail -c
.DEFAULT_GOAL := help
.PHONY: help up status demo forge mistakes audit week staff access new-password new-secrets connect \
	disconnect ask exam backup drill copies restore sheet addresses down reset browser format check test

# A global PYTHONPATH, such as the one a sourced ROS 2 setup sets, would put its
# packages and pytest plugins ahead of the virtual environment's.
unexport PYTHONPATH

# Without build records an image keeps its id until something in it changes, so a second
# "make up" does not restart the site and the CRM for nothing.
export BUILDX_NO_DEFAULT_ATTESTATIONS := 1

PHP_TOOLS := legal-ops-lab/php-tools
IN_PHP_TOOLS := docker run --rm --user $(shell id -u):$(shell id -g) --volume "$(CURDIR)":/lab
UV := uv run --locked
HOOK := docker compose exec -T --user www-data crm bin/command legal:hook

# Hands a letter to the firm's mail server from the server of an invented client.
define send_from_the_client
(echo "Date: $$(date --rfc-email)"; cat mail/demo/$(1)) | docker compose exec -T outside \
	/mailpit sendmail --smtp-addr smtp.fictio.test:25 --from anna@klient.test $(2)
endef

help: ## List the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-13s %s\n", $$1, $$2}'

up: ## Build and start the lab, then say where everything is
	@scripts/up.sh

status: ## Does everything work, and if not, since when
	@docker compose exec -T watch python3 -m watch status

demo: ## Invented clients and matters for the CRM, and a letter to the office
	docker compose exec -T --user www-data crm bin/command legal:demo
	@$(call send_from_the_client,client.eml,office@fictio.test)

forge: ## Write to a lawyer in the name of a colleague, and see the mail server refuse it
	@! ($(call send_from_the_client,forged.eml,ostap@fictio.test))

mistakes: ## Put a page with typical mistakes on the site, for the audit to find
	docker compose exec -T site wp fictio content mistakes

audit: ## Look at the whole site now, and bring the board up to date
	docker compose exec -T audit python3 -m tasks.audit now

week: ## Tell the office now what the week was like on the board
	docker compose exec -T audit python3 -m tasks.audit week

staff: ## Open, change and close accounts as staff/people.toml says (asks first)
	@python3 -m staff apply

access: ## Who can open what in the mail, the CRM, the website and on the board
	@python3 -m staff access

new-password: ## End the sessions and passwords of somebody: make new-password NAME=ostap
	@python3 -m staff new-password $(if $(NAME),"$(NAME)",$(error Say whose: make new-password NAME=ostap))

new-secrets: ## Change the passwords and keys of all programs, after a break-in (asks first)
	@read -rp "Change the passwords and keys of all programs, and those of admin? [y/N] " answer; [[ $$answer == y ]]
	scripts/secrets.sh new
	@scripts/up.sh

connect: ## Report new inquiries to Make or Zapier too: make connect URL=https://… (alone: a list)
	@$(HOOK) $(if $(URL),add "$(URL)",list)

disconnect: ## Stop reporting to it: make disconnect URL=https://…
	@$(HOOK) remove "$(if $(URL),$(URL),$(error Say from where: make disconnect URL=https://…))"

ask: ## Ask the assistant here instead of by mail: make ask Q="не приходить код"
	$(if $(value Q),,$(error Ask something: make ask Q="не приходить код"))
	@docker compose exec -T assistant python3 -m assistant ask "$$Q"

exam: ## Ask the assistant many questions and count the right answers
	@docker compose exec -T assistant python3 -m assistant exam $(PART)

backup: ## Make a copy of everything now, not at the next full hour
	@docker compose exec -T backup python3 -m backup now

drill: ## Try now whether the last copy can be restored
	@docker compose exec -T backup python3 -m backup drill

copies: ## List the copies in the vault
	@docker compose exec -T backup python3 -m backup restic snapshots --compact

restore: ## Bring everything back from a copy (asks first): make restore COPY=1a2b3c4d
	@scripts/restore.sh $(or $(COPY),latest)

sheet: ## Write down what is needed when this computer is gone
	@python3 scripts/sheet.py

addresses: ## Where to open everything, and which file has the password
	@scripts/addresses.sh

down: ## Stop the lab and keep its data
	docker compose down --remove-orphans

reset: ## Stop the lab and delete its data (asks first)
	@read -rp "Delete the site, the CRM and all their data? [y/N] " answer; [[ $$answer == y ]]
	docker compose down --volumes --remove-orphans

browser: ## Download the browser for the end-to-end tests
	$(UV) playwright install --only-shell chromium

format: ## Format the PHP and Python code
	docker build --quiet --tag $(PHP_TOOLS) tools/php
	$(IN_PHP_TOOLS) $(PHP_TOOLS) php-cs-fixer fix --quiet
	$(UV) ruff format .
	$(UV) ruff check --fix .

check: ## Style, static analysis and unit tests (no lab needed)
	docker compose config --quiet
	docker build --quiet --tag $(PHP_TOOLS) tools/php
	$(IN_PHP_TOOLS):ro $(PHP_TOOLS) scripts/check-php.sh
	$(UV) ruff format --check .
	$(UV) ruff check .
	$(UV) mypy
	$(UV) pytest --ignore=tests/e2e tests

test: ## End-to-end tests against a second, empty lab that is removed afterwards
	scripts/secrets.sh
	scripts/test.sh
