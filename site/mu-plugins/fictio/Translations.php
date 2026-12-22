<?php

declare(strict_types=1);

namespace Fictio;

use WP_Post;

/** Pairs of pages that say the same in the two languages. Both have the same translation key. */
final class Translations
{
    public const KEY = 'fictio_translation';

    private const POST_TYPES = ['page', 'post'];

    public static function register(): void
    {
        add_action('init', static function (): void {
            foreach (self::POST_TYPES as $type) {
                register_post_meta($type, self::KEY, [
                    'type' => 'string',
                    'single' => true,
                    'show_in_rest' => true,
                    'sanitize_callback' => 'sanitize_key',
                    'auth_callback' => static fn(): bool => current_user_can('edit_pages'),
                ]);
            }
        });
        add_action('enqueue_block_editor_assets', self::addEditorPanel(...));
        add_action('wp_head', self::printAlternates(...), 2);
        add_filter('privacy_policy_url', self::privacyPolicyUrl(...), 10, 2);
    }

    /** The page or article being shown; null on lists and errors. */
    public static function currentPost(): ?WP_Post
    {
        $post = is_singular() ? get_queried_object() : null;

        return $post instanceof WP_Post ? $post : null;
    }

    /**
     * @return array<string, string> Addresses of the page by language, its own included. Empty
     *     when the page has no translation.
     */
    public static function urls(?WP_Post $post): array
    {
        $key = $post === null ? '' : (string) get_post_meta($post->ID, self::KEY, true);

        if ($key === '') {
            return [];
        }

        $posts = get_posts([
            'post_type' => self::POST_TYPES,
            'post_status' => 'publish',
            'meta_key' => self::KEY,
            'meta_value' => $key,
            'numberposts' => count(Language::cases()),
            'suppress_filters' => false,
        ]);
        $urls = [];

        foreach ($posts as $version) {
            $urls[Language::ofPost($version)->value] = (string) get_permalink($version);
        }

        return count($urls) > 1 ? $urls : [];
    }

    private static function addEditorPanel(): void
    {
        $file = __DIR__ . '/translation-panel.js';
        $settings = [
            'key' => self::KEY,
            'types' => self::POST_TYPES,
            'title' => 'Переклад',
            'label' => 'Ключ перекладу',
            'help' => 'Однакове слово в українській та англійській версіях сторінки: латинські літери, цифри, дефіс. Наприклад, contacts.',
        ];

        wp_enqueue_script(
            'fictio-translation',
            plugins_url(basename($file), $file),
            ['wp-components', 'wp-core-data', 'wp-data', 'wp-editor', 'wp-element', 'wp-plugins'],
            (string) filemtime($file),
            ['in_footer' => true],
        );
        wp_add_inline_script('fictio-translation', 'window.fictioTranslation = ' . wp_json_encode($settings, JSON_HEX_TAG) . ';', 'before');
    }

    /** WordPress knows one privacy policy; an English form links to its English version. */
    private static function privacyPolicyUrl(string $url, int $policyId): string
    {
        return self::urls(get_post($policyId))[Language::current()->value] ?? $url;
    }

    /** Tells search engines which page to show to whom. */
    private static function printAlternates(): void
    {
        $urls = self::urls(self::currentPost());

        if ($urls === []) {
            return;
        }

        foreach ([...$urls, 'x-default' => $urls[Language::English->value]] as $language => $url) {
            printf("<link rel=\"alternate\" hreflang=\"%s\" href=\"%s\">\n", esc_attr($language), esc_url($url));
        }
    }
}
