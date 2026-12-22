<?php

declare(strict_types=1);

namespace LegalIntake\Core;

/**
 * Tries often at first, because most outages are short, then every quarter of an hour, so that
 * a request does not wait much longer than the CRM was down. It never gives up on its own: a
 * request stays in the queue until the CRM takes it or an administrator decides.
 */
final class RetrySchedule
{
    private const DELAYS_MINUTES = [1, 2, 5, 15];

    /** Seconds to wait after the given number of failed attempts. */
    public static function delay(int $failedAttempts): int
    {
        $last = count(self::DELAYS_MINUTES) - 1;

        return self::DELAYS_MINUTES[min(max($failedAttempts, 1) - 1, $last)] * 60;
    }
}
