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

    /** What was created once. It belongs to the editors, who may also have deleted it. */
    private const SEEDED_OPTION = 'fictio_seeded_content';

    /** The language prefix is the first folder; a file's path is its address on the site. */
    private const TYPES = ['pages' => 'page', 'articles' => 'post', 'menus' => 'wp_navigation'];

    /**
     * Creates the pages that this site has not had yet. The others belong to the editors: what
     * they changed or deleted stays that way, unless --overwrite is given.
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
                $result = $isNew || isset($options['overwrite'])
                    ? $this->save($type, $path, ContentFile::read($file), isset($options['overwrite']))
                    : 'kept';
                $counts[$result]++;
                $seeded[] = "$folder/$path";
            }
        }

        update_option(self::SEEDED_OPTION, array_values(array_unique($seeded)), false);
        flush_rewrite_rules();

        WP_CLI::success(sprintf('created %d, updated %d, kept %d', $counts['created'], $counts['updated'], $counts['kept']));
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
    private function save(string $type, string $path, ContentFile $file, bool $isOverwriting): string
    {
        $existing = get_page_by_path($type === 'post' ? basename($path) : $path, OBJECT, $type);

        if ($existing !== null && !$isOverwriting) {
            return 'kept';
        }

        $data = [
            'ID' => $existing->ID ?? 0,
            'post_type' => $type,
            'post_status' => 'publish',
            'post_name' => basename($path),
            'post_parent' => $type === 'page' ? $this->parentId($path) : 0,
            'post_title' => $file->title,
            'post_excerpt' => $file->description,
            'post_content' => $file->content,
            'page_template' => $file->template,
            'meta_input' => $file->translationKey === '' ? [] : [Translations::KEY => $file->translationKey],
        ];

        if ($type === 'post') {
            $data['post_category'] = [$this->categoryId(dirname($path))];
            $data['post_date'] = $file->date;
        }

        $id = wp_insert_post(wp_slash($data), true);

        if (is_wp_error($id)) {
            WP_CLI::error("$path: " . $id->get_error_message());
        }

        return $existing === null ? 'created' : 'updated';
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
