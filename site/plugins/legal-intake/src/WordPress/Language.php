<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

/** The form speaks the language of the page it is on. */
final class Language
{
    private const LOCALES = ['uk' => 'uk', 'en' => 'en_US'];

    public static function current(): string
    {
        return str_starts_with(determine_locale(), 'uk') ? 'uk' : 'en';
    }

    /**
     * For calls that have no page of their own, such as the REST endpoint. A filter and not
     * switch_to_locale(), which does nothing when WordPress's own translation is not installed.
     */
    public static function use(string $language): void
    {
        add_filter('locale', static fn(): string => self::LOCALES[$language], 100);
        unload_textdomain('legal-intake', reloadable: true);
    }
}
