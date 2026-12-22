<?php

declare(strict_types=1);

namespace Fictio;

use WP_Post;

/**
 * The site is in Ukrainian, and everything under /en/ is in English. The address alone decides,
 * so no cookie is needed and a cache or a search engine sees one language per address.
 */
enum Language: string
{
    case Ukrainian = 'uk';
    case English = 'en';

    /** The page that is the English home page; its slug is the prefix of all English addresses. */
    public const ENGLISH_ROOT = 'en';

    public static function register(): void
    {
        add_filter('locale', static fn(string $locale): string => is_admin() ? $locale : self::current()->locale());
    }

    public static function current(): self
    {
        $path = (string) wp_parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH);

        return self::ofPath($path);
    }

    public static function ofPath(string $path): self
    {
        return preg_match('#^/' . self::ENGLISH_ROOT . '(/|$)#', $path) === 1 ? self::English : self::Ukrainian;
    }

    public static function ofPost(WP_Post $post): self
    {
        return self::ofPath((string) wp_parse_url((string) get_permalink($post), PHP_URL_PATH));
    }

    public function locale(): string
    {
        return match ($this) {
            self::Ukrainian => 'uk',
            self::English => 'en_US',
        };
    }

    /** The name of the language in that language, as a switcher shows it. */
    public function label(): string
    {
        return match ($this) {
            self::Ukrainian => 'Українською',
            self::English => 'In English',
        };
    }

    public function homeUrl(): string
    {
        return $this === self::English ? home_url('/' . self::ENGLISH_ROOT . '/') : home_url('/');
    }
}
