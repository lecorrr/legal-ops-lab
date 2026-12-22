<?php

declare(strict_types=1);

namespace LegalOpsLab\Tests;

use PHPUnit\Framework\TestCase;

/** The version is written in several places, for people and for WordPress. */
final class VersionTest extends TestCase
{
    /** @dataProvider places */
    public function testIsTheOneInTheChangelog(string $file, string $pattern): void
    {
        self::assertSame(self::find('CHANGELOG.md', '/^## (\S+) \(/m'), self::find($file, $pattern));
    }

    /**
     * @return iterable<string, array{string, string}>
     */
    public static function places(): iterable
    {
        yield 'readme' => ['README.md', '/^Version (\S+) has/m'];
        yield 'plugin' => ['site/plugins/legal-intake/legal-intake.php', '/^ \* Version: (\S+)$/m'];
        yield 'tests' => ['tests/e2e/pyproject.toml', '/^version = "(\S+)"$/m'];
        yield 'theme' => ['site/themes/fictio/style.css', '/^Version: (\S+)$/m'];
    }

    private static function find(string $file, string $pattern): string
    {
        $text = (string) file_get_contents(__DIR__ . "/../../$file");

        self::assertSame(1, preg_match($pattern, $text, $match), "$file does not name its version");

        return $match[1];
    }
}
