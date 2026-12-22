<?php

declare(strict_types=1);

namespace LegalIntake\Core;

final class Uuid
{
    public static function random(): string
    {
        return self::fromHex(bin2hex(random_bytes(16)));
    }

    /** A version 4 UUID with the given 32 hexadecimal digits, of which six bits are overwritten. */
    public static function fromHex(string $hex): string
    {
        $hex[12] = '4';
        $hex[16] = dechex(hexdec($hex[16]) & 0x3 | 0x8);

        return implode('-', [
            substr($hex, 0, 8),
            substr($hex, 8, 4),
            substr($hex, 12, 4),
            substr($hex, 16, 4),
            substr($hex, 20),
        ]);
    }
}
