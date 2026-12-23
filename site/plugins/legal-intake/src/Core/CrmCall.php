<?php

declare(strict_types=1);

namespace LegalIntake\Core;

/** What the CRM is asked for one entry of the queue. */
final readonly class CrmCall
{
    /**
     * @param array<string, string> $data
     */
    private function __construct(
        public string $method,
        public string $path,
        public array $data = [],
        public bool $isSigned = false,
        public bool $isLink = false,
    ) {}

    /**
     * @param string $kind A form or a link.
     * @param array<string, string> $payload What the queue has kept.
     */
    public static function for(string $kind, array $payload, string $newsKey): self
    {
        $id = $payload['id'] ?? '';

        return match ($kind) {
            Form::News->value => new self('POST', "LeadCapture/$newsKey", $payload),
            NewsLink::Confirm->value => new self('POST', "News/confirm/$id", isLink: true),
            NewsLink::Leave->value => new self('POST', "Campaign/unsubscribe/$id", isLink: true),
            NewsLink::Return->value => new self('DELETE', "Campaign/unsubscribe/$id", isLink: true),
            default => new self('POST', 'Inquiry', $payload, isSigned: true),
        };
    }

    public function outcome(int $status): Outcome
    {
        // For a link this means that it has run out. For the others the CRM is not ready.
        return $this->isLink && in_array($status, [404, 410], true) ? Outcome::Gone : Outcome::fromHttpStatus($status);
    }
}
