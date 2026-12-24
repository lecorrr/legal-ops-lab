<?php

declare(strict_types=1);

add_action('after_setup_theme', static function (): void {
    load_theme_textdomain('fictio', get_theme_file_path('languages'));
    add_editor_style('assets/css/site.css');
});

add_action('wp_enqueue_scripts', static function (): void {
    wp_enqueue_style('fictio', get_theme_file_uri('assets/css/site.css'), [], wp_get_theme()->get('Version'));
});

add_action('init', static function (): void {
    register_block_pattern_category('fictio', ['label' => 'Fictio']);

    // Browsers draw emoji themselves; WordPress's script for old ones would load on every page.
    remove_action('wp_head', 'print_emoji_detection_script', 7);
    remove_action('wp_print_styles', 'print_emoji_styles');
    remove_action('wp_enqueue_scripts', 'wp_enqueue_emoji_styles');
});

add_action('wp_head', static function (): void {
    printf("<link rel=\"icon\" type=\"image/svg+xml\" href=\"%s\">\n", esc_url(get_theme_file_uri('assets/icon.svg')));

    // Both fonts are "optional" in theme.json: a page keeps the font it was drawn with and does not
    // jump when another one arrives. So a font has to be on its way from the start, or nobody sees it
    // on the first page. Contracts are on some pages only.
    $fonts = ['fixel'];

    if (is_singular() && str_contains(get_post()->post_content ?? '', 'redline')) {
        $fonts[] = 'contract-serif';
    }

    foreach ($fonts as $font) {
        printf("<link rel=\"preload\" as=\"font\" type=\"font/woff2\" href=\"%s\" crossorigin>\n", esc_url(get_theme_file_uri("assets/fonts/$font.woff2")));
    }
}, 1);

add_filter('document_title_separator', static fn(): string => '|');
