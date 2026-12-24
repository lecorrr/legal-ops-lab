<?php

declare(strict_types=1);

namespace LegalOpsLab\Tests\Site;

use Fictio\Redirects;
use PHPUnit\Framework\TestCase;

final class RedirectsTest extends TestCase
{
    private const FILE = __DIR__ . '/../../../site/content/redirects.txt';

    public function testReadsTheAddressesAndLeavesOutTheRest(): void
    {
        $text = "# /comment/ /line/\n/old/ /new/\n\n/tab/\t/target/  \n/alone/\nhttps://bank.test/ /new/\n/two/ /words/ /more/\n";

        self::assertSame(['/old/' => '/new/', '/tab/' => '/target/'], Redirects::parse($text));
    }

    /** The site leaves out a line that it does not understand, and nobody would notice. */
    public function testTheFileOfTheRepositoryIsRight(): void
    {
        $text = (string) file_get_contents(self::FILE);
        $lines = array_filter(explode("\n", $text), static fn(string $line): bool => $line !== '' && $line[0] !== '#');
        $redirects = Redirects::parse($text);

        self::assertCount(count($lines), $redirects, 'a line has mistakes, or an old address has two new ones');

        foreach ($redirects as $old => $new) {
            self::assertStringEndsWith('/', $old);
            self::assertStringEndsWith('/', $new);
            self::assertArrayNotHasKey($new, $redirects, "$old leads to $new, which has moved as well");
        }
    }
}
