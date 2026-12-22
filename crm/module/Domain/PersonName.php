<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Domain;

/**
 * The website asks for a name in one field, the CRM keeps first and last names apart.
 */
final readonly class PersonName
{
    private const PATRONYMIC = '/(ович|евич|йович|ілліч|івна|ївна)$/u';

    private function __construct(
        public string $first,
        public string $last,
    ) {}

    public static function split(string $fullName): self
    {
        $words = preg_split('/\s+/u', trim($fullName), -1, PREG_SPLIT_NO_EMPTY) ?: [];

        if (count($words) < 2) {
            return new self('', $words[0] ?? '');
        }

        // "Коваленко Олена Іванівна" is the official order: last name, first name, patronymic.
        if (count($words) === 3 && preg_match(self::PATRONYMIC, mb_strtolower($words[2])) === 1) {
            return new self("$words[1] $words[2]", $words[0]);
        }

        $last = array_pop($words);

        return new self(implode(' ', $words), $last);
    }
}
