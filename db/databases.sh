#!/usr/bin/env bash
# One database and one account for each application, so neither can read the other's data.
# Runs on every start: it creates what is missing and sets the passwords from secrets/.
set -euo pipefail

secret() {
    local value
    value="$(<"/run/secrets/$1")"

    if [[ ! $value =~ ^[A-Za-z0-9_-]+$ ]]; then
        echo "$1: use only letters, digits, '-' and '_'" >&2
        return 1
    fi

    printf '%s' "$value"
}

MYSQL_PWD="$(secret db_root_password)"
export MYSQL_PWD

for name in site crm tasks; do
    password="$(secret "${name}_db_password")"

    mariadb --host=db --user=root <<SQL
CREATE DATABASE IF NOT EXISTS $name CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS '$name'@'%';
ALTER USER '$name'@'%' IDENTIFIED BY '$password';
GRANT ALL PRIVILEGES ON $name.* TO '$name'@'%';
SQL
    echo "database $name is ready"
done

# For the backup, which only reads. MariaDB shows triggers and events to nobody without the rights to
# them.
password="$(secret backup_db_password)"

mariadb --host=db --user=root <<SQL
CREATE USER IF NOT EXISTS 'backup'@'%';
ALTER USER 'backup'@'%' IDENTIFIED BY '$password';
$(for name in site crm tasks; do
    echo "GRANT SELECT, SHOW VIEW, SHOW CREATE ROUTINE, TRIGGER, EVENT ON $name.* TO 'backup'@'%';"
done)
SQL
