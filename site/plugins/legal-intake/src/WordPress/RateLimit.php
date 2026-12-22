<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

/** Counts requests per visitor. The address itself is not kept, only a keyed hash of it. */
final readonly class RateLimit
{
    private const MAX_REQUESTS = 5;
    private const WINDOW_SECONDS = 600;

    public function __construct(#[\SensitiveParameter] private string $key) {}

    public function isExceededBy(string $address): bool
    {
        $name = 'legal_intake_rate_' . substr(hash_hmac('sha256', $address, $this->key), 0, 32);
        $window = (int) floor(time() / self::WINDOW_SECONDS);
        [$countedWindow, $count] = get_transient($name) ?: [$window, 0];
        $count = $countedWindow === $window ? $count + 1 : 1;

        set_transient($name, [$window, $count], self::WINDOW_SECONDS);

        return $count > self::MAX_REQUESTS;
    }
}
