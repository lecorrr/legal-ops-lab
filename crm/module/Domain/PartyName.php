<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Domain;

/**
 * Reduces the name of a person or a company to a key for the conflict check. The key is the
 * same whether the name was typed in Ukrainian or in Latin letters, with or without quotes,
 * a legal form or a patronymic, and in any word order.
 *
 * The folding is deliberately coarse. Equal keys mean that a person has to look at the two
 * names, not that they belong to one party.
 */
final class PartyName
{
    private const LEGAL_FORM_PHRASES = [
        'товариство з обмеженою відповідальністю',
        'товариство з додатковою відповідальністю',
        'приватне акціонерне товариство',
        'публічне акціонерне товариство',
        'акціонерне товариство',
        'приватне підприємство',
        'державне підприємство',
        'фізична особа підприємець',
        'адвокатське об єднання',
        'sp z o o',
        's r o',
        'd o o',
        'l l c',
    ];

    private const LEGAL_FORMS = [
        'тов', 'тзов', 'тдв', 'пп', 'дп', 'ат', 'прат', 'пат', 'фоп', 'ао',
        'llc', 'ltd', 'limited', 'inc', 'incorporated', 'corp', 'corporation', 'co', 'company',
        'plc', 'lp', 'llp', 'gmbh', 'ag', 'ug', 'kg', 'sa', 'sas', 'sarl', 'srl', 'spa', 'bv',
        'nv', 'ab', 'as', 'oy', 'oü', 'ou', 'sro', 'doo', 'kft', 'sia', 'uab', 'lda', 'tov', 'fop',
    ];

    private const PATRONYMIC = '/(ович|евич|йович|ілліч|івна|ївна|овна|евна'
        . '|ovych|ovich|evych|evich|ivna|yivna|ovna|evna)$/u';

    private const CYRILLIC_TO_LATIN = [
        'а' => 'a', 'б' => 'b', 'в' => 'v', 'г' => 'h', 'ґ' => 'g', 'д' => 'd', 'е' => 'e',
        'є' => 'ye', 'ж' => 'zh', 'з' => 'z', 'и' => 'y', 'і' => 'i', 'ї' => 'yi', 'й' => 'y',
        'к' => 'k', 'л' => 'l', 'м' => 'm', 'н' => 'n', 'о' => 'o', 'п' => 'p', 'р' => 'r',
        'с' => 's', 'т' => 't', 'у' => 'u', 'ф' => 'f', 'х' => 'kh', 'ц' => 'ts', 'ч' => 'ch',
        'ш' => 'sh', 'щ' => 'shch', 'ь' => '', 'ю' => 'yu', 'я' => 'ya',
        'ё' => 'yo', 'ъ' => '', 'ы' => 'y', 'э' => 'e',
    ];

    /** Applied in this order, so that a longer spelling wins over the letters inside it. */
    private const SPELLINGS = [
        '/shch|sch/' => 'sh',
        '/kh/' => 'h',
        '/tz|ts/' => 'c',
        '/ph/' => 'f',
        '/ck/' => 'k',
        '/x/' => 'ks',
        '/w/' => 'v',
        '/q/' => 'k',
        '/g/' => 'h',
        '/[iyj]+([aeou])/' => '$1',
        '/[iyj]+/' => 'i',
        '/(.)\1+/' => '$1',
    ];

    public static function companyKey(string $name): ?string
    {
        return self::key(self::words($name));
    }

    /** One word is not enough to tell one person from another, so it gives no key. */
    public static function personKey(string $name): ?string
    {
        $words = self::words($name);

        return count($words) < 2 ? null : self::key($words);
    }

    /**
     * @return list<string>
     */
    private static function words(string $name): array
    {
        $text = mb_strtolower($name);
        $text = str_replace(["и\u{0306}", "і\u{0308}"], ['й', 'ї'], $text);
        $text = str_replace(["'", '’', 'ʼ', '`', '´'], '', $text);
        $text = trim((string) preg_replace('/[^\p{L}\p{N}]+/u', ' ', $text));

        foreach (self::LEGAL_FORM_PHRASES as $phrase) {
            $text = trim(str_replace(" $phrase ", ' ', " $text "));
        }

        $words = $text === '' ? [] : explode(' ', $text);
        $meaningful = array_values(array_diff($words, self::LEGAL_FORMS));
        $words = $meaningful === [] ? $words : $meaningful;

        if (count($words) < 3) {
            return $words;
        }

        return array_values(array_filter(
            $words,
            static fn(string $word): bool => preg_match(self::PATRONYMIC, $word) !== 1,
        ));
    }

    /**
     * @param list<string> $words
     */
    private static function key(array $words): ?string
    {
        $folded = array_filter(array_map(self::fold(...), $words), static fn(string $word) => $word !== '');
        sort($folded);

        return $folded === [] ? null : implode(' ', $folded);
    }

    private static function fold(string $word): string
    {
        $latin = strtr($word, self::CYRILLIC_TO_LATIN);

        return (string) preg_replace(array_keys(self::SPELLINGS), array_values(self::SPELLINGS), $latin);
    }
}
