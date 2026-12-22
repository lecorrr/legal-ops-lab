<?php

declare(strict_types=1);

namespace Fictio;

use WP_Block;
use WP_Post;

/**
 * Articles are posts at /articles/<slug>/ and /en/articles/<slug>/. The language of an article
 * is a category that editors choose in the usual place.
 */
final class Articles
{
    private const TAXONOMY = 'category';

    public static function register(): void
    {
        add_action('init', static function (): void {
            add_rewrite_rule('^' . Language::ENGLISH_ROOT . '/articles/([^/]+)/?$', 'index.php?name=$matches[1]', 'top');
        });
        add_filter('post_link', static function (string $url, WP_Post $post): string {
            return self::isEnglish($post)
                ? str_replace(home_url('/articles/'), home_url('/' . Language::ENGLISH_ROOT . '/articles/'), $url)
                : $url;
        }, 10, 2);
        add_action('template_redirect', self::redirectToOwnLanguage(...));
        add_filter('query_loop_block_query_vars', self::onlyCurrentLanguage(...), 10, 2);
    }

    private static function isEnglish(WP_Post $post): bool
    {
        return has_term(Language::English->value, self::TAXONOMY, $post);
    }

    /** An English article opened without /en/ would have an English text in a Ukrainian page. */
    private static function redirectToOwnLanguage(): void
    {
        $post = Translations::currentPost();

        if ($post?->post_type === 'post' && self::isEnglish($post) !== (Language::current() === Language::English)) {
            wp_safe_redirect((string) get_permalink($post), 301);
            exit;
        }
    }

    /**
     * A list of articles on an English page shows English articles.
     *
     * @param array<string, mixed> $query
     * @return array<string, mixed>
     */
    private static function onlyCurrentLanguage(array $query, WP_Block $block): array
    {
        if (($query['post_type'] ?? '') === 'post') {
            $query['tax_query'] = [
                ...(array) ($query['tax_query'] ?? []),
                ['taxonomy' => self::TAXONOMY, 'field' => 'slug', 'terms' => Language::current()->value],
            ];
        }

        return $query;
    }
}
