FROM wordpress:7.2.0-php8.3-apache

ADD --checksum=sha256:9fa301a5a49818abc77f5a0c70656978487cefc53150c1abc3ac2562d733a161 --chmod=755 \
    https://github.com/wp-cli/wp-cli/releases/download/v3.0.1/wp-cli-3.0.1.phar /usr/local/bin/wp

# The code stays in the image and is served from there. The usual way copies it to a volume on
# the first start, and then a new image does not update the site.
WORKDIR /usr/src/wordpress

RUN set -eux; \
    find /etc/apache2 -name '*.conf' -type f -exec sed -ri \
        -e "s!/var/www/html!$PWD!g" -e "s!Directory /var/www/!Directory $PWD!g" '{}' +; \
    rm -rf wp-config-docker.php wp-config-sample.php readme.html license.txt \
        wp-content/plugins/* wp-content/themes/*; \
    mkdir -p wp-content/uploads; \
    chown -R root:root .; \
    chown www-data:www-data wp-content/uploads

# WordPress itself in Ukrainian, for the admin area and dates. WordPress.org names the newest
# translation there is, which can be the one of an earlier version. Without any, the site works
# with English dates and an English admin area.
RUN set -eux; \
    mkdir wp-content/languages; \
    version="$(php -r 'require "wp-includes/version.php"; echo $wp_version;')"; \
    package="$(curl -fsSL "https://api.wordpress.org/translations/core/1.0/?version=$version" \
        | php -r '$answer = json_decode(stream_get_contents(STDIN), true); \
            echo array_column($answer["translations"] ?? [], "package", "language")["uk"] ?? "";')"; \
    if [ "${package#https://downloads.wordpress.org/}" != "$package" ] \
        && curl -fsSL -o /tmp/uk.zip "$package"; then \
        php -r '$zip = new ZipArchive(); exit($zip->open("/tmp/uk.zip") === true && $zip->extractTo("wp-content/languages") ? 0 : 1);'; \
        rm /tmp/uk.zip; \
    else \
        echo "WARNING: got no Ukrainian translation for WordPress $version"; \
    fi

# The second step at sign-in, made by the people who make WordPress. As a must-use plugin it cannot
# be switched off in the admin area.
ADD --checksum=sha256:59d7c75f57966b93cc59657a0c14d58f247ba6f350b081c8602b3cacdc51e473 \
    https://github.com/WordPress/two-factor/releases/download/0.17.0/two-factor.zip /tmp/two-factor.zip
RUN php -r '$zip = new ZipArchive(); exit($zip->open("/tmp/two-factor.zip") === true && $zip->extractTo("wp-content/mu-plugins") ? 0 : 1);'

COPY php.ini "$PHP_INI_DIR/conf.d/site.ini"
COPY apache.conf /etc/apache2/conf-enabled/site.conf
COPY wp-config.php .
COPY mu-plugins wp-content/mu-plugins
COPY plugins wp-content/plugins
COPY themes wp-content/themes
COPY content /usr/src/content
COPY bin /usr/local/bin/

USER www-data
