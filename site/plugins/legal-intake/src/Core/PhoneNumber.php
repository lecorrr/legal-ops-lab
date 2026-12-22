<?php

declare(strict_types=1);

namespace LegalIntake\Core;

final class PhoneNumber
{
    private const UKRAINE = '380';

    /**
     * Turns "067 123-45-67" and "+38 (067) 123 45 67" into "+380671234567". A foreign number has
     * to start with "+" or "00". Returns null when it cannot be a phone number.
     */
    public static function normalize(string $input): ?string
    {
        $input = trim($input);

        if (preg_match('/^[+\d\s().\-]+$/', $input) !== 1) {
            return null;
        }

        $digits = (string) preg_replace('/\D+/', '', $input);

        if (!str_starts_with($input, '+')) {
            $digits = match (true) {
                str_starts_with($digits, '00') => substr($digits, 2),
                strlen($digits) === 10 && $digits[0] === '0' => self::UKRAINE . substr($digits, 1),
                strlen($digits) === 12 && str_starts_with($digits, self::UKRAINE) => $digits,
                default => '',
            };
        }

        // E.164 allows fifteen digits; the shortest numbers with a country code have eight.
        return preg_match('/^[1-9]\d{7,14}$/', $digits) === 1 ? "+$digits" : null;
    }
}
