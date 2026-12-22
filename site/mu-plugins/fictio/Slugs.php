<?php

declare(strict_types=1);

namespace Fictio;

/**
 * Gives pages with a Ukrainian title an address in Latin letters. A Cyrillic address turns into
 * a row of percent signs as soon as somebody copies it into a message.
 */
final class Slugs
{
    /** The official romanization of Ukrainian (resolution 55 of the Cabinet of Ministers, 2010). */
    private const LETTERS = [
        'а' => 'a', 'б' => 'b', 'в' => 'v', 'г' => 'h', 'ґ' => 'g', 'д' => 'd', 'е' => 'e',
        'є' => 'ie', 'ж' => 'zh', 'з' => 'z', 'и' => 'y', 'і' => 'i', 'ї' => 'i', 'й' => 'i',
        'к' => 'k', 'л' => 'l', 'м' => 'm', 'н' => 'n', 'о' => 'o', 'п' => 'p', 'р' => 'r',
        'с' => 's', 'т' => 't', 'у' => 'u', 'ф' => 'f', 'х' => 'kh', 'ц' => 'ts', 'ч' => 'ch',
        'ш' => 'sh', 'щ' => 'shch', 'ь' => '', 'ю' => 'iu', 'я' => 'ia', 'зг' => 'zgh',
    ];

    private const AT_THE_START_OF_A_WORD = ['є' => 'ye', 'ї' => 'yi', 'й' => 'y', 'ю' => 'yu', 'я' => 'ya'];

    public static function register(): void
    {
        // Priority 9 is just before WordPress makes a slug from what is left. Other contexts
        // look up existing slugs and must not change them.
        add_filter(
            'sanitize_title',
            static fn(string $title, string $rawTitle, string $context): string => $context === 'save' ? self::romanize($title) : $title,
            9,
            3,
        );
    }

    public static function romanize(string $text): string
    {
        $text = mb_strtolower($text);
        $text = str_replace(["и\u{0306}", "і\u{0308}"], ['й', 'ї'], $text);
        $text = str_replace(["'", '’', 'ʼ'], '', $text);
        $text = (string) preg_replace_callback(
            '/(?<!\p{L})[єїйюя]/u',
            static fn(array $match): string => self::AT_THE_START_OF_A_WORD[$match[0]],
            $text,
        );

        return strtr($text, self::LETTERS);
    }
}
