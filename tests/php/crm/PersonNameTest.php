<?php

declare(strict_types=1);

namespace LegalOpsLab\Tests\Crm;

use Espo\Modules\Legal\Domain\PersonName;
use PHPUnit\Framework\TestCase;

final class PersonNameTest extends TestCase
{
    /** @dataProvider names */
    public function testSplitsANameTypedInOneField(string $typed, string $first, string $last): void
    {
        $name = PersonName::split($typed);

        self::assertSame([$first, $last], [$name->first, $name->last]);
    }

    public function names(): iterable
    {
        yield 'first and last' => ['Олена Коваленко', 'Олена', 'Коваленко'];
        yield 'official order' => ['Коваленко Олена Іванівна', 'Олена Іванівна', 'Коваленко'];
        yield 'patronymic in the middle' => ['Олена Іванівна Коваленко', 'Олена Іванівна', 'Коваленко'];
        yield 'one word' => ['Олена', '', 'Олена'];
        yield 'extra spaces' => ["  John \u{00A0} Smith ", 'John', 'Smith'];
    }
}
