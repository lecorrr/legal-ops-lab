<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

/**
 * The plugin is configured with constants in wp-config.php, not in the database: the keys then
 * do not show in the admin area and do not travel with a database copy.
 */
final readonly class Settings
{
    public string $crmUrl;
    public string $apiKey;
    public string $apiSecret;
    public string $caFile;
    public string $alertEmail;

    /** The key of the CRM's own web form for the news. */
    public string $newsKey;

    /** The path of the page with the news form. The links in the letters lead there. */
    public string $newsPage;

    /** The bot that sends the news, such as https://t.me/some_bot. */
    public string $telegramUrl;

    public function __construct()
    {
        $this->crmUrl = rtrim(self::constant('LEGAL_INTAKE_CRM_URL'), '/');
        $this->apiKey = self::constant('LEGAL_INTAKE_API_KEY');
        $this->apiSecret = self::constant('LEGAL_INTAKE_API_SECRET');
        $this->caFile = self::constant('LEGAL_INTAKE_CA_FILE');
        $this->alertEmail = self::constant('LEGAL_INTAKE_ALERT_EMAIL');
        $this->newsKey = self::constant('LEGAL_INTAKE_NEWS_KEY');
        $this->newsPage = self::constant('LEGAL_INTAKE_NEWS_PAGE');
        $this->telegramUrl = self::constant('LEGAL_INTAKE_TELEGRAM_URL');
    }

    /** Signs form tokens and encrypts waiting requests. Made of AUTH_KEY and AUTH_SALT in wp-config.php. */
    public function secret(): string
    {
        return wp_salt('auth');
    }

    public function isCrmConfigured(): bool
    {
        return $this->crmUrl !== '' && $this->apiKey !== '' && $this->apiSecret !== '';
    }

    private static function constant(string $name): string
    {
        return defined($name) ? (string) constant($name) : '';
    }
}
