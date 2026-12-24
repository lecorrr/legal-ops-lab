<?php

declare(strict_types=1);

namespace Fictio;

/** Leads from the address that a page had to the one it has now, as content/redirects.txt says. */
final class Redirects
{
    private const FILE = '/usr/src/content/redirects.txt';

    public static function register(): void
    {
        // Before WordPress guesses which page with a similar address was meant.
        add_action('template_redirect', self::lead(...), 0);
    }

    /**
     * @return array<string, string> New addresses by the old ones. A line without both is left out.
     */
    public static function parse(string $text): array
    {
        preg_match_all('~^(/\S*)[ \t]+(/\S*)[ \t]*$~m', $text, $lines, PREG_SET_ORDER);

        return array_column($lines, 2, 1);
    }

    /** A page that is there wins, so a wrong line cannot hide one. */
    private static function lead(): void
    {
        if (!is_404()) {
            return;
        }

        [$path, $query] = [...explode('?', (string) ($_SERVER['REQUEST_URI'] ?? ''), 2), ''];
        $target = self::parse((string) file_get_contents(self::FILE))[trailingslashit($path)] ?? '';

        if ($target !== '') {
            wp_safe_redirect(home_url($target) . ($query === '' ? '' : "?$query"), 301);
            exit;
        }
    }
}
