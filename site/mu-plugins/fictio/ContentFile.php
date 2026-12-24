<?php

declare(strict_types=1);

namespace Fictio;

use RuntimeException;

/** A page in the repository: "name: value" lines, an empty line, and the blocks. */
final readonly class ContentFile
{
    private const FIELDS = ['title', 'search-title', 'description', 'translation', 'template', 'date'];

    private function __construct(
        public string $title,
        public string $searchTitle,
        public string $description,
        public string $translationKey,
        public string $template,
        public string $date,
        public string $content,
    ) {}

    public static function read(string $path): self
    {
        [$head, $content] = [...explode("\n\n", (string) file_get_contents($path), 2), ''];
        $values = array_fill_keys(self::FIELDS, '');

        foreach (explode("\n", $head) as $line) {
            [$name, $value] = [...explode(': ', $line, 2), ''];

            if (!isset($values[$name])) {
                throw new RuntimeException("$path: unknown field '$name'");
            }

            $values[$name] = trim($value);
        }

        if ($values['title'] === '' || trim($content) === '') {
            throw new RuntimeException("$path: a title and content are required");
        }

        return new self(
            title: $values['title'],
            searchTitle: $values['search-title'],
            description: $values['description'],
            translationKey: $values['translation'],
            template: $values['template'],
            date: $values['date'],
            content: trim($content),
        );
    }
}
