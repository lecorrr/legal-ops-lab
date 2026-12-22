<?php

declare(strict_types=1);

namespace LegalIntake\Core;

/**
 * A signed mark in every rendered form. It tells when the page was opened, which stops the
 * simplest bots, and gives the submission its id, so that a double click is one request.
 */
final readonly class FormToken
{
    private const MIN_SECONDS = 2;
    private const MAX_SECONDS = 7 * 24 * 3600;

    private function __construct(
        private string $nonce,
        private int $issuedAt,
    ) {}

    public static function issue(int $now, #[\SensitiveParameter] string $key): string
    {
        $payload = bin2hex(random_bytes(16)) . '.' . $now;

        return $payload . '.' . self::sign($payload, $key);
    }

    /** Null when the token was not made here. */
    public static function parse(string $token, #[\SensitiveParameter] string $key): ?self
    {
        if (preg_match('/^([0-9a-f]{32})\.(\d{1,12})\.([0-9a-f]{64})$/', $token, $parts) !== 1) {
            return null;
        }

        [, $nonce, $issuedAt, $signature] = $parts;

        return hash_equals(self::sign("$nonce.$issuedAt", $key), $signature)
            ? new self($nonce, (int) $issuedAt)
            : null;
    }

    public function isTooFresh(int $now): bool
    {
        return $now - $this->issuedAt < self::MIN_SECONDS;
    }

    public function isExpired(int $now): bool
    {
        return $now - $this->issuedAt > self::MAX_SECONDS;
    }

    /** A UUID made of the token's random part: the same form always gives the same id. */
    public function submissionId(): string
    {
        return Uuid::fromHex($this->nonce);
    }

    private static function sign(string $payload, string $key): string
    {
        return hash_hmac('sha256', $payload, $key);
    }
}
