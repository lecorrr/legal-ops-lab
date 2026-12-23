<?php

/**
 * The site's configuration. What differs between environments comes from the container's
 * environment, passwords and keys from the files that Docker mounts as secrets.
 */

declare(strict_types=1);

(static function (): void {
    $variable = static function (string $name): string {
        $value = getenv($name);

        if ($value === false || $value === '') {
            error_log("wp-config.php: the environment variable $name is not set");
            http_response_code(500);
            exit(1);
        }

        return $value;
    };
    $secret = static function (string $name) use ($variable): string {
        $value = trim((string) @file_get_contents($variable('SECRETS_DIR') . "/$name"));

        if ($value === '') {
            error_log("wp-config.php: the secret $name is missing or empty");
            http_response_code(500);
            exit(1);
        }

        return $value;
    };

    define('DB_HOST', $variable('SITE_DB_HOST'));
    define('DB_NAME', 'site');
    define('DB_USER', 'site');
    define('DB_PASSWORD', $secret('site_db_password'));
    define('DB_CHARSET', 'utf8mb4');
    define('DB_COLLATE', '');

    $salt = $secret('site_salt');

    foreach (['AUTH', 'SECURE_AUTH', 'LOGGED_IN', 'NONCE'] as $scheme) {
        define("{$scheme}_KEY", hash_hmac('sha256', "$scheme key", $salt));
        define("{$scheme}_SALT", hash_hmac('sha256', "$scheme salt", $salt));
    }

    // Browsers leave the standard port out, and WordPress would send them back to it forever.
    define('WP_HOME', (string) preg_replace('/:443$/', '', $variable('SITE_URL')));
    define('WP_SITEURL', WP_HOME);
    define('WP_ENVIRONMENT_TYPE', $variable('SITE_ENVIRONMENT'));
    define('FORCE_SSL_ADMIN', true);

    // The code comes only from the image, so nobody can add a plugin or edit a file from the
    // admin area, and an update is a new image that has been tested.
    define('DISALLOW_FILE_MODS', true);
    define('AUTOMATIC_UPDATER_DISABLED', true);

    // The site-cron container runs the scheduled tasks every minute, with or without visitors.
    define('DISABLE_WP_CRON', true);

    define('WP_POST_REVISIONS', 20);
    define('WP_DEBUG', false);

    define('FICTIO_SMTP_HOST', $variable('SITE_SMTP_HOST'));
    define('FICTIO_SMTP_PORT', (int) $variable('SITE_SMTP_PORT'));
    define('FICTIO_SMTP_PASSWORD', $secret('site_mail_password'));
    define('FICTIO_MAIL_FROM', $variable('SITE_MAIL_FROM'));
    define('FICTIO_CA_FILE', $variable('SECRETS_DIR') . '/ca.crt');

    define('LEGAL_INTAKE_CRM_URL', $variable('CRM_URL'));
    define('LEGAL_INTAKE_API_KEY', $secret('website_api_key'));
    define('LEGAL_INTAKE_API_SECRET', $secret('website_api_secret'));
    define('LEGAL_INTAKE_CA_FILE', FICTIO_CA_FILE);
    define('LEGAL_INTAKE_ALERT_EMAIL', $variable('SITE_ALERT_EMAIL'));
    define('LEGAL_INTAKE_NEWS_KEY', $secret('news_key'));
    define('LEGAL_INTAKE_NEWS_PAGE', '/pidpyska/');
    define('LEGAL_INTAKE_TELEGRAM_URL', $variable('TELEGRAM_BOT_URL'));
})();

$table_prefix = 'wp_';

// The web server in front ends TLS and says so in this header.
if (($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? '') === 'https') {
    $_SERVER['HTTPS'] = 'on';
}

if (!defined('ABSPATH')) {
    define('ABSPATH', __DIR__ . '/');
}

require_once ABSPATH . 'wp-settings.php';
