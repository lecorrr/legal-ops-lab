<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\CrmCall;
use LegalIntake\Core\CrmSignature;
use LegalIntake\Core\Form;
use LegalIntake\Core\Outcome;

/** Hands one entry of the queue to EspoCRM. */
final readonly class CrmClient
{
    public function __construct(private Settings $settings) {}

    /**
     * @param string $kind The form or the link that the entry is of.
     * @param array<string, string> $payload
     * @return array{Outcome, string} The outcome and the CRM's record id, or the reason of a failure.
     */
    public function send(string $kind, array $payload, int $timeoutSeconds): array
    {
        $isKeyMissing = $kind === Form::News->value && $this->settings->newsKey === '';

        if ($isKeyMissing || !$this->settings->isCrmConfigured()) {
            return [Outcome::Retry, 'The CRM address or key is not set in wp-config.php'];
        }

        $call = CrmCall::for($kind, $payload, $this->settings->newsKey);
        $response = wp_remote_request("{$this->settings->crmUrl}/api/v1/{$call->path}", [
            'method' => $call->method,
            'timeout' => $timeoutSeconds,
            'redirection' => 0,
            'headers' => ['Content-Type' => 'application/json', ...$this->signature($call)],
            'body' => $call->data === [] ? null : (string) wp_json_encode($call->data),
            ...($this->settings->caFile === '' ? [] : ['sslcertificates' => $this->settings->caFile]),
        ]);

        if (is_wp_error($response)) {
            return [Outcome::Retry, $response->get_error_message()];
        }

        $status = (int) wp_remote_retrieve_response_code($response);
        $outcome = $call->outcome($status);

        if ($outcome === Outcome::Delivered) {
            $record = json_decode(wp_remote_retrieve_body($response), true);

            return [$outcome, is_array($record) ? (string) ($record['id'] ?? '') : ''];
        }

        $reason = wp_remote_retrieve_header($response, 'x-status-reason');

        return [$outcome, trim("The CRM answered $status " . (is_string($reason) ? $reason : ''))];
    }

    /**
     * @return array<string, string>
     */
    private function signature(CrmCall $call): array
    {
        return $call->isSigned
            ? ['X-Hmac-Authorization' => CrmSignature::header(
                $call->method,
                $call->path,
                $this->settings->apiKey,
                $this->settings->apiSecret,
            )]
            : [];
    }
}
