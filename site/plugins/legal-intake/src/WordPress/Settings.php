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

    public function __construct()
    {
        $this->crmUrl = rtrim(self::constant('LEGAL_INTAKE_CRM_URL'), '/');
        $this->apiKey = self::constant('LEGAL_INTAKE_API_KEY');
        $this->apiSecret = self::constant('LEGAL_INTAKE_API_SECRET');
        $this->caFile = self::constant('LEGAL_INTAKE_CA_FILE');
        $this->alertEmail = self::constant('LEGAL_INTAKE_ALERT_EMAIL');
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
