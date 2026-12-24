<?php

declare(strict_types=1);

namespace Fictio;

use WP_CLI;
use WP_Post;
use WP_Term;

/** Creates the site's pages, articles and menus from the files in the repository. */
final class ContentCommand
{
    private const DIRECTORY = '/usr/src/content';

    private const PAGE_WITH_MISTAKES = 'zrazok-z-pomylkamy';

    /** What was created once. It belongs to the editors, who may also have deleted it. */
    private const SEEDED_OPTION = 'fictio_seeded_content';

    /** On every page: hashes of the file it was made of, and of the page as it was then. */
    private const SOURCE = '_fictio_source';

    /** The language prefix is the first folder; a file's path is its address on the site. */
    private const TYPES = ['pages' => 'page', 'articles' => 'post', 'menus' => 'wp_navigation'];

    /**
     * Creates the pages that this site has not had yet, and brings the news of the repository to
     * those that nobody has edited. The others belong to the editors: what they changed or deleted
     * stays that way, unless --overwrite is given.
     *
     * ## OPTIONS
     *
     * [--overwrite]
     * : Bring every page back to what is in the files.
     *
     * @param list<string> $arguments
     * @param array<string, mixed> $options
     */
    public function seed(array $arguments, array $options): void
    {
        $counts = ['created' => 0, 'updated' => 0, 'kept' => 0];
        $seeded = (array) get_option(self::SEEDED_OPTION, []);

        foreach (self::TYPES as $folder => $type) {
            foreach ($this->files($folder) as $path => $file) {
                $isNew = !in_array("$folder/$path", $seeded, true);
                $result = $this->bringIn($type, $path, $file, $isNew, isset($options['overwrite']));
                $counts[$result]++;
                $seeded[] = "$folder/$path";
            }
        }

        update_option(self::SEEDED_OPTION, array_values(array_unique($seeded)), false);
        flush_rewrite_rules();

        WP_CLI::success(sprintf('created %d, updated %d, kept %d', $counts['created'], $counts['updated'], $counts['kept']));
    }

    /**
     * Puts a page with typical mistakes on the site, for the audit to find.
     *
     * @param list<string> $arguments
     */
    public function mistakes(array $arguments): void
    {
        $page = get_page_by_path(self::PAGE_WITH_MISTAKES);
        $saved = $this->save('page', self::PAGE_WITH_MISTAKES, ContentFile::read(self::DIRECTORY . '/mistakes.html'), $page->ID ?? 0);

        WP_CLI::success(get_permalink($saved) . ' has them. To see what the audit says: make audit');
    }

    /**
     * @return array<string, string> Files by path without the extension, parents before children.
     */
    private function files(string $folder): array
    {
        $files = [];
        $root = self::DIRECTORY . "/$folder/";

        foreach (new \RecursiveIteratorIterator(new \RecursiveDirectoryIterator($root, \FilesystemIterator::SKIP_DOTS)) as $file) {
            $files[substr($file->getPathname(), strlen($root), -strlen('.html'))] = $file->getPathname();
        }

        uksort($files, static fn(string $a, string $b): int => [substr_count($a, '/'), $a] <=> [substr_count($b, '/'), $b]);

        return $files;
    }

    /** @return 'created'|'updated'|'kept' */
    private function bringIn(string $type, string $path, string $file, bool $isNew, bool $isOverwriting): string
    {
        $page = get_page_by_path($type === 'post' ? basename($path) : $path, OBJECT, $type);
        $source = (string) md5_file($file);
        $isWanted = $page instanceof WP_Post ? !$isNew && self::isOutdated($page, $source) : $isNew;

        if (!$isWanted && !$isOverwriting) {
            return 'kept';
        }

        $saved = $this->save($type, $path, ContentFile::read($file), $page->ID ?? 0);
        update_post_meta($saved->ID, self::SOURCE, [$source, self::fingerprint($saved)]);

        return $page === null ? 'created' : 'updated';
    }

    /** The file has changed since, and the page has not. */
    private static function isOutdated(WP_Post $page, string $source): bool
    {
        $before = get_post_meta($page->ID, self::SOURCE, true);

        // Pages from before version 0.4 have no mark. They are as they were if nobody saved them again.
        return is_array($before)
            ? $before[0] !== $source && $before[1] === self::fingerprint($page)
            : $page->post_modified_gmt === $page->post_date_gmt;
    }

    private static function fingerprint(WP_Post $page): string
    {
        $searchTitle = (string) get_post_meta($page->ID, Seo::TITLE, true);

        // Pages from before version 0.5 have no search title, and their marks were made without one.
        return md5("{$page->post_title}\n{$page->post_excerpt}\n{$page->post_content}" . ($searchTitle === '' ? '' : "\n$searchTitle"));
    }

    /** @param int $id Of the page that is replaced, or 0. */
    private function save(string $type, string $path, ContentFile $file, int $id): WP_Post
    {
        $data = [
            'ID' => $id,
            'post_type' => $type,
            'post_status' => 'publish',
            'post_name' => basename($path),
            'post_parent' => $type === 'page' ? $this->parentId($path) : 0,
            'post_title' => $file->title,
            'post_excerpt' => $file->description,
            'post_content' => $file->content,
            'page_template' => $file->template,
            'meta_input' => [
                Seo::TITLE => $file->searchTitle,
                ...($file->translationKey === '' ? [] : [Translations::KEY => $file->translationKey]),
            ],
        ];

        if ($type === 'post') {
            $data['post_category'] = [$this->categoryId(dirname($path))];
            $data['post_date'] = $file->date;
        }

        $id = wp_insert_post(wp_slash($data), true);

        if (is_wp_error($id)) {
            WP_CLI::error("$path: " . $id->get_error_message());
        }

        $page = get_post($id);

        return $page instanceof WP_Post ? $page : WP_CLI::error("$path: the page was not saved");
    }

    private function parentId(string $path): int
    {
        if (!str_contains($path, '/')) {
            return 0;
        }

        $parent = get_page_by_path(dirname($path));

        return $parent instanceof WP_Post ? $parent->ID : WP_CLI::error("$path: there is no parent page");
    }

    private function categoryId(string $language): int
    {
        $category = get_term_by('slug', $language, 'category');

        return $category instanceof WP_Term
            ? $category->term_id
            : wp_insert_category(['cat_name' => Language::from($language)->label(), 'category_nicename' => $language]);
    }
}
