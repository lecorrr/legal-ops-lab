<?php

declare(strict_types=1);

namespace Fictio;

/** The parts of the header and footer that depend on the language of the page. */
final class LanguageBlocks
{
    public static function register(): void
    {
        add_action('init', static function (): void {
            register_block_type('fictio/language-switcher', [
                'api_version' => 3,
                'title' => 'Language switcher',
                'category' => 'theme',
                'icon' => 'translation',
                'supports' => ['autoRegister' => true, 'html' => false],
                'render_callback' => self::renderSwitcher(...),
            ]);
        });
        add_filter('render_block_data', self::chooseMenu(...));
        add_filter('render_block_core/site-title', self::linkToLanguageHome(...));
    }

    private static function renderSwitcher(): string
    {
        $current = Language::current();
        $other = $current === Language::English ? Language::Ukrainian : Language::English;
        $url = Translations::urls(Translations::currentPost())[$other->value] ?? $other->homeUrl();

        return sprintf(
            '<a class="language-switcher" href="%s" hreflang="%s" lang="%s">%s</a>',
            esc_url($url),
            esc_attr($other->value),
            esc_attr($other->value),
            esc_html($other->label()),
        );
    }

    /**
     * The header has one navigation block for both languages. Editors keep two menus, whose
     * names are "main-uk" and "main-en", and the block takes the one that fits the page.
     *
     * @param array<string, mixed> $block
     * @return array<string, mixed>
     */
    private static function chooseMenu(array $block): array
    {
        $name = $block['attrs']['metadata']['name'] ?? '';

        if ($block['blockName'] !== 'core/navigation' || !in_array($name, ['main', 'footer'], true)) {
            return $block;
        }

        $menu = get_page_by_path($name . '-' . Language::current()->value, OBJECT, 'wp_navigation');

        if ($menu !== null) {
            $block['attrs']['ref'] = $menu->ID;
        }

        return $block;
    }

    private static function linkToLanguageHome(string $html): string
    {
        return str_replace(
            sprintf('href="%s"', esc_url(home_url())),
            sprintf('href="%s"', esc_url(Language::current()->homeUrl())),
            $html,
        );
    }
}
