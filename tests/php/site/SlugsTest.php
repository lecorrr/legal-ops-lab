<?php

declare(strict_types=1);

namespace LegalOpsLab\Tests\Site;

use Fictio\Slugs;
use PHPUnit\Framework\TestCase;

final class SlugsTest extends TestCase
{
    /**
     * Most examples are from the table of the resolution itself.
     *
     * @dataProvider names
     */
    public function testFollowsTheOfficialRomanization(string $ukrainian, string $latin): void
    {
        self::assertSame($latin, Slugs::romanize($ukrainian));
    }

    /**
     * @return iterable<string, array{string, string}>
     */
    public static function names(): iterable
    {
        yield 'є at the start and inside' => ['Єнакієве', 'yenakiieve'];
        yield 'ї at the start and inside' => ['Їжакевич, Кадиївка', 'yizhakevych, kadyivka'];
        yield 'й at the start and inside' => ['Йосипівка, Стрий', 'yosypivka, stryi'];
        yield 'ю at the start and inside' => ['Юрій, Корюківка', 'yurii, koriukivka'];
        yield 'я at the start and inside' => ['Яготин, Костянтин', 'yahotyn, kostiantyn'];
        yield 'зг is not zh' => ['Згорани, Розгон', 'zghorany, rozghon'];
        yield 'щ' => ['Гоща', 'hoshcha'];
        yield 'soft sign and apostrophe' => ["Знам'янка, Русь", 'znamianka, rus'];
        yield 'letters typed as two characters' => ["Стр\u{0438}\u{0438}\u{0306}", 'stryi'];
        yield 'Latin letters and digits stay' => ['GDPR 2026: що нового', 'gdpr 2026: shcho novoho'];
    }
}
