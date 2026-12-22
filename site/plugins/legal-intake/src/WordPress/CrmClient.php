<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\CrmSignature;
use LegalIntake\Core\Outcome;

/** Hands one request to EspoCRM. */
final readonly class CrmClient
{
    private const PATH = 'Inquiry';

    public function __construct(private Settings $settings) {}

    /**
     * @param array<string, string> $inquiry
     * @return array{Outcome, string} The outcome and the CRM's record id, or the reason of a failure.
     */
    public function send(array $inquiry, int $timeoutSeconds): array
    {
        if (!$this->settings->isCrmConfigured()) {
            return [Outcome::Retry, 'The CRM address or key is not set in wp-config.php'];
        }

        $response = wp_remote_post("{$this->settings->crmUrl}/api/v1/" . self::PATH, [
            'timeout' => $timeoutSeconds,
            'redirection' => 0,
            'headers' => [
                'Content-Type' => 'application/json',
                'X-Hmac-Authorization' => CrmSignature::header(
                    'POST',
                    self::PATH,
                    $this->settings->apiKey,
                    $this->settings->apiSecret,
                ),
            ],
            'body' => (string) wp_json_encode($inquiry),
            ...($this->settings->caFile === '' ? [] : ['sslcertificates' => $this->settings->caFile]),
        ]);

        if (is_wp_error($response)) {
            return [Outcome::Retry, $response->get_error_message()];
        }

        $status = (int) wp_remote_retrieve_response_code($response);
        $outcome = Outcome::fromHttpStatus($status);

        if ($outcome === Outcome::Delivered) {
            $record = json_decode(wp_remote_retrieve_body($response), true);

            return [$outcome, is_array($record) ? (string) ($record['id'] ?? '') : ''];
        }

        $reason = wp_remote_retrieve_header($response, 'x-status-reason');

        return [$outcome, trim("The CRM answered $status " . (is_string($reason) ? $reason : ''))];
    }
}
