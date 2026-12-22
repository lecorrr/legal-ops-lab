<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Domain;

use DateTimeImmutable;

final class WorkingTime
{
    /**
     * The moment when the given number of working minutes has passed.
     *
     * @param iterable<array{DateTimeImmutable, DateTimeImmutable}> $intervals Working time from
     *     the starting moment on, in order.
     * @return ?DateTimeImmutable Null when the intervals end first.
     */
    public static function after(iterable $intervals, int $minutes): ?DateTimeImmutable
    {
        $left = $minutes * 60;

        foreach ($intervals as [$start, $end]) {
            $length = $end->getTimestamp() - $start->getTimestamp();

            if ($length >= $left) {
                return $start->modify("+$left seconds");
            }

            $left -= $length;
        }

        return null;
    }
}
