<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Domain;

use InvalidArgumentException;

/**
 * One of the firm's instructions, written in docs/uk, as an article of the knowledge base.
 */
final readonly class Instruction
{
    /** The port of the lab in the files. A real server has none. */
    private const PORT = ':7443';

    /**
     * @param string $name The file's name without its ending, such as "pershyi-den".
     * @param string $text What is in it.
     */
    public function __construct(
        private string $name,
        private string $text,
    ) {}

    /** The same in every CRM, so that links and the questions of the exam keep leading here. */
    public function id(): string
    {
        return self::idOf($this->name);
    }

    /** @return non-empty-string */
    public function title(): string
    {
        if (preg_match('/^# (.+)$/mu', $this->text, $match) !== 1) {
            throw new InvalidArgumentException("$this->name has no title.");
        }

        return $match[1];
    }

    /**
     * @param string $crmUrl Where this CRM is. The other addresses of the firm have the same port.
     * @param array<string, string> $titles The names of the files and the titles of all instructions.
     */
    public function body(string $crmUrl, array $titles): string
    {
        $port = parse_url($crmUrl, PHP_URL_PORT);
        [, $body] = explode($this->title(), $this->text, 2);
        $linked = preg_replace_callback(
            '/\[[^]]+]\(([a-z-]+)\.md\)/',
            static function (array $link) use ($titles): string {
                $title = $titles[$link[1]] ?? throw new InvalidArgumentException("There is no instruction $link[1].");

                return "[$title](#KnowledgeBaseArticle/view/" . self::idOf($link[1]) . ')';
            },
            $body,
        );

        return self::asTheCrmShowsIt(trim(str_replace(self::PORT, $port ? ":$port" : '', (string) $linked)));
    }

    /**
     * EspoCRM ends a line where the text does, and in the files that only keeps the lines short. An
     * address without its marks is one to click on.
     */
    private static function asTheCrmShowsIt(string $markdown): string
    {
        $whole = preg_replace('/(?<=\S)\n *(?![\s|#>]|[-*] |\d+\. )/u', ' ', $markdown);

        return (string) preg_replace('/`(https:\/\/[^`]+)`/', '$1', (string) $whole);
    }

    /** EspoCRM has room for 17 characters. */
    private static function idOf(string $name): string
    {
        return 'kb' . str_replace('-', '', $name);
    }
}
