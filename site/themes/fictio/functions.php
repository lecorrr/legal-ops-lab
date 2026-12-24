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

    // Every page needs this font at once. The one of the contracts, which is on some pages only, is
    // "optional" in theme.json: where it comes late, the text stays as it is and does not jump.
    printf("<link rel=\"preload\" as=\"font\" type=\"font/woff2\" href=\"%s\" crossorigin>\n", esc_url(get_theme_file_uri('assets/fonts/fixel.woff2')));
}, 1);

add_filter('document_title_separator', static fn(): string => '|');
