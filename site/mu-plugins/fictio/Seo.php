<?php

declare(strict_types=1);

namespace Fictio;

use WP_Post;

/**
 * What search engines and link previews read. The description is the page's excerpt. The title is
 * that of the page, unless an editor has written another one for the search results.
 */
final class Seo
{
    public const TITLE = 'fictio_search_title';

    private const POST_TYPES = ['page', 'post'];

    public static function register(): void
    {
        add_action('init', self::registerFields(...));
        add_action('enqueue_block_editor_assets', self::addEditorPanel(...));
        add_filter('pre_get_document_title', self::documentTitle(...));
        add_action('wp_head', self::printMeta(...), 1);
        add_action('wp_head', self::printStructuredData(...), 3);
        add_action('template_redirect', self::hideThinArchives(...), 1);
        add_filter(
            'wp_sitemaps_add_provider',
            static fn(mixed $provider, string $name): mixed => $name === 'posts' ? $provider : false,
            10,
            2,
        );
    }

    private static function registerFields(): void
    {
        add_post_type_support('page', 'excerpt');

        foreach (self::POST_TYPES as $type) {
            register_post_meta($type, self::TITLE, [
                'type' => 'string',
                'single' => true,
                'show_in_rest' => true,
                'sanitize_callback' => 'sanitize_text_field',
                'auth_callback' => static fn(): bool => current_user_can('edit_pages'),
            ]);
        }
    }

    private static function addEditorPanel(): void
    {
        $file = __DIR__ . '/search-panel.js';
        $settings = [
            'key' => self::TITLE,
            'types' => self::POST_TYPES,
            'title' => 'Пошук',
            'searchTitle' => 'Заголовок у пошуку',
            'searchTitleHelp' => 'Для Google і для вкладки браузера. Якщо порожньо, там буде назва сторінки. Довший за 60 знаків Google зазвичай обрізає.',
            'description' => 'Опис',
            'descriptionHelp' => 'Одне-два речення під заголовком у пошуку, від 50 до 160 знаків. Це те саме поле, що й «Уривок».',
        ];

        wp_enqueue_script(
            'fictio-search',
            plugins_url(basename($file), $file),
            ['wp-components', 'wp-core-data', 'wp-data', 'wp-editor', 'wp-element', 'wp-plugins'],
            (string) filemtime($file),
            ['in_footer' => true],
        );
        wp_add_inline_script('fictio-search', 'window.fictioSearch = ' . wp_json_encode($settings, JSON_HEX_TAG) . ';', 'before');
    }

    /** WordPress prints what this returns as it is. */
    private static function documentTitle(string $title): string
    {
        $own = self::searchTitle(Translations::currentPost());

        return $own === '' ? $title : esc_html($own);
    }

    private static function searchTitle(?WP_Post $post): string
    {
        return $post === null ? '' : trim((string) get_post_meta($post->ID, self::TITLE, true));
    }

    private static function printMeta(): void
    {
        $post = Translations::currentPost();
        $description = $post === null ? '' : trim($post->post_excerpt);

        if ($description === '') {
            return;
        }

        $properties = [
            'og:title' => self::searchTitle($post) ?: wp_strip_all_tags(get_the_title($post)),
            'og:description' => $description,
            'og:url' => (string) get_permalink($post),
            'og:type' => $post->post_type === 'post' ? 'article' : 'website',
            'og:site_name' => get_bloginfo('name'),
            'og:locale' => Language::current() === Language::English ? 'en_US' : 'uk_UA',
        ];

        printf("<meta name=\"description\" content=\"%s\">\n", esc_attr($description));

        foreach ($properties as $property => $content) {
            printf("<meta property=\"%s\" content=\"%s\">\n", esc_attr($property), esc_attr($content));
        }
    }

    private static function printStructuredData(): void
    {
        $post = Translations::currentPost();

        if ($post === null) {
            return;
        }

        $data = match (true) {
            $post->post_type === 'post' => self::article($post),
            is_front_page(), $post->post_name === Language::ENGLISH_ROOT => self::firm(),
            default => self::breadcrumbs($post),
        };

        printf(
            "<script type=\"application/ld+json\">%s</script>\n",
            wp_json_encode(['@context' => 'https://schema.org', ...$data], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_HEX_TAG),
        );
    }

    /**
     * @return array<string, mixed>
     */
    private static function firm(): array
    {
        return [
            '@type' => 'LegalService',
            'name' => get_bloginfo('name'),
            'url' => Language::current()->homeUrl(),
            'email' => 'office@fictio.test',
            'areaServed' => ['UA', 'EU'],
            'availableLanguage' => ['uk', 'en'],
        ];
    }

    /**
     * @return array<string, mixed>
     */
    private static function article(WP_Post $post): array
    {
        return [
            '@type' => 'Article',
            'headline' => get_the_title($post),
            'inLanguage' => Language::current()->value,
            'datePublished' => get_the_date(DATE_ATOM, $post),
            'dateModified' => get_the_modified_date(DATE_ATOM, $post),
            'mainEntityOfPage' => get_permalink($post),
            'author' => ['@type' => 'Organization', 'name' => get_bloginfo('name')],
        ];
    }

    /**
     * @return array<string, mixed>
     */
    private static function breadcrumbs(WP_Post $post): array
    {
        $trail = array_map(
            static fn(int $id): array => [get_the_title($id), get_permalink($id)],
            [...array_reverse(get_post_ancestors($post)), $post->ID],
        );

        if (Language::current() === Language::Ukrainian) {
            array_unshift($trail, [get_bloginfo('name'), home_url('/')]);
        }

        return [
            '@type' => 'BreadcrumbList',
            'itemListElement' => array_map(
                static fn(int $index, array $page): array => [
                    '@type' => 'ListItem',
                    'position' => $index + 1,
                    'name' => $page[0],
                    'item' => $page[1],
                ],
                array_keys($trail),
                $trail,
            ),
        ];
    }

    /** Category, author, date and attachment pages only repeat what the articles page has. */
    private static function hideThinArchives(): void
    {
        global $wp_query;

        if (is_category() || is_tag() || is_author() || is_date() || is_attachment()) {
            $wp_query->set_404();
            status_header(404);
            nocache_headers();
        }
    }
}
