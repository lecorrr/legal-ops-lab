<?php

declare(strict_types=1);

namespace LegalOpsLab\Tests;

use PHPUnit\Framework\TestCase;

/** A missing translation shows a visitor or a lawyer an English line, and nobody else notices. */
final class TranslationsTest extends TestCase
{
    private const ROOT = __DIR__ . '/../..';

    /** @dataProvider wordPressDomains */
    public function testEveryTextOfTheSiteIsTranslated(string $domain, string $file, array $folders): void
    {
        $translated = array_keys((require self::ROOT . "/$file")['messages']);
        $used = array_merge(...array_map(fn(string $folder): array => $this->texts($folder, $domain), $folders));

        self::assertNotEmpty($used);
        self::assertSame([], array_values(array_diff($used, $translated)), 'texts without a translation');
        self::assertSame([], array_values(array_diff($translated, $used)), 'translations nothing uses');
    }

    public function wordPressDomains(): iterable
    {
        yield 'plugin' => ['legal-intake', 'site/plugins/legal-intake/languages/legal-intake-uk.l10n.php', ['site/plugins']];
        yield 'theme' => ['fictio', 'site/themes/fictio/languages/uk.l10n.php', ['site/themes', 'site/mu-plugins']];
    }

    public function testTheCrmHasTheSameLabelsInBothLanguages(): void
    {
        $folder = self::ROOT . '/crm/module/Resources/i18n';

        foreach (glob("$folder/en_US/*.json") as $path) {
            $ukrainian = "$folder/uk_UA/" . basename($path);

            self::assertFileExists($ukrainian);
            self::assertSame($this->keys($path), $this->keys($ukrainian), basename($path));
        }
    }

    /**
     * @return list<string>
     */
    private function texts(string $folder, string $domain): array
    {
        $texts = [];

        foreach (new \RecursiveIteratorIterator(new \RecursiveDirectoryIterator(self::ROOT . "/$folder", \FilesystemIterator::SKIP_DOTS)) as $file) {
            if ($file->getExtension() !== 'php' || str_contains($file->getPathname(), '/languages/')) {
                continue;
            }

            preg_match_all(
                '/\b(?:__|esc_html__|esc_attr__)\(\s*(\'(?:[^\'\\\\]|\\\\.)*\'|"(?:[^"\\\\]|\\\\.)*")\s*,\s*\'' . $domain . '\'/s',
                (string) file_get_contents($file->getPathname()),
                $matches,
            );

            foreach ($matches[1] as $literal) {
                $texts[] = $this->value($literal);
            }
        }

        return array_values(array_unique($texts));
    }

    /** The value of a PHP string literal without variables. */
    private function value(string $literal): string
    {
        $text = substr($literal, 1, -1);

        return $literal[0] === "'"
            ? str_replace(["\\'", '\\\\'], ["'", '\\'], $text)
            : str_replace(['\\n', '\\$', '\\"'], ["\n", '$', '"'], $text);
    }

    /**
     * @return list<string>
     */
    private function keys(string $path): array
    {
        $keys = [];
        $data = json_decode((string) file_get_contents($path), true, flags: JSON_THROW_ON_ERROR);

        array_walk($data, function (array $labels, string $section) use (&$keys): void {
            foreach ($labels as $name => $label) {
                $keys[] = "$section.$name";

                foreach (is_array($label) ? array_keys($label) : [] as $option) {
                    $keys[] = "$section.$name.$option";
                }
            }
        });
        sort($keys);

        return $keys;
    }
}
