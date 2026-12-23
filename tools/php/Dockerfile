# The PHP checks: unit tests, static analysis and code style, with the exact code of WordPress
# and EspoCRM that the images run.
FROM wordpress:7.2.0-php8.3-apache AS wordpress
FROM espocrm/espocrm:10.1.8 AS espocrm

FROM ubuntu:24.04

RUN apt-get update \
    && apt-get install --yes --no-install-recommends \
        ca-certificates php8.3-cli php8.3-mbstring php8.3-xml phpunit shellcheck \
    && rm -rf /var/lib/apt/lists/*

ADD --checksum=sha256:cffaef13a39181cf196706da6540a9a987430306716044860cb04677d5406690 --chmod=755 \
    https://github.com/phpstan/phpstan/releases/download/2.4.1/phpstan.phar /usr/local/bin/phpstan
ADD --checksum=sha256:b5250585d52f38ab769a53af0be737ae8723aaf67e2f195ebdbae8a086e7a5f0 --chmod=755 \
    https://github.com/PHP-CS-Fixer/PHP-CS-Fixer/releases/download/v3.95.33/php-cs-fixer.phar /usr/local/bin/php-cs-fixer

ADD --checksum=sha256:9fa301a5a49818abc77f5a0c70656978487cefc53150c1abc3ac2562d733a161 --chmod=755 \
    https://github.com/wp-cli/wp-cli/releases/download/v3.0.1/wp-cli-3.0.1.phar /usr/local/bin/wp-cli.phar
RUN php -d phar.readonly=0 -r '(new Phar("/usr/local/bin/wp-cli.phar"))->extractTo("/tmp/wp-cli");' \
    && mkdir -p /reference/wp-cli \
    && cp /tmp/wp-cli/vendor/wp-cli/wp-cli/php/class-wp-cli.php /reference/wp-cli/ \
    && rm -r /tmp/wp-cli

ADD --checksum=sha256:59d7c75f57966b93cc59657a0c14d58f247ba6f350b081c8602b3cacdc51e473 \
    https://github.com/WordPress/two-factor/releases/download/0.17.0/two-factor.zip /tmp/two-factor.zip
RUN php -r '(new PharData("/tmp/two-factor.zip"))->extractTo("/reference");'

COPY --from=wordpress /usr/src/wordpress /reference/wordpress
COPY --from=espocrm /var/www/html/application /reference/espocrm/application
COPY --from=espocrm /var/www/html/vendor /reference/espocrm/vendor

WORKDIR /lab
