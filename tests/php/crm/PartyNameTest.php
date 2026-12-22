<?php

declare(strict_types=1);

namespace LegalOpsLab\Tests\Crm;

use Espo\Modules\Legal\Domain\PartyName;
use PHPUnit\Framework\TestCase;

final class PartyNameTest extends TestCase
{
    /** @dataProvider companies */
    public function testOneCompanyHasOneKeyHoweverItIsWritten(string ...$spellings): void
    {
        self::assertCount(1, array_unique(array_map(PartyName::companyKey(...), $spellings)));
    }

    public function companies(): iterable
    {
        yield 'legal form, quotes, alphabet' => [
            'ТОВ «Вигаданий Лис»', 'Вигаданий Лис', '"Вигаданий Лис", ТОВ', 'Vyhadanyi Lys LLC', 'VYHADANYY LYS',
            'Товариство з обмеженою відповідальністю "Вигаданий Лис"',
        ];
        yield 'foreign forms' => ['Kite Example OÜ', 'kite example', 'Kite Example Sp. z o.o.', 'KITE EXAMPLE, Ltd.'];
        yield 'apostrophes' => ["Кав'ярня", 'Кав’ярня', 'Кавʼярня'];
    }

    /** @dataProvider people */
    public function testOnePersonHasOneKeyHoweverTheNameIsWritten(string ...$spellings): void
    {
        self::assertCount(1, array_unique(array_map(PartyName::personKey(...), $spellings)));
        self::assertNotNull(PartyName::personKey($spellings[0]));
    }

    public function people(): iterable
    {
        yield 'order, patronymic, alphabet' => [
            'Савчук Ігор Петрович', 'Ігор Савчук', 'Ігор Петрович Савчук', 'Ihor Savchuk', 'IGOR SAVCHUK',
        ];
        yield 'spellings of one sound' => ['Юрій Щербак', 'Yurii Shcherbak', 'Yuriy Scherbak', 'Iurii Shcherbak'];
        yield 'letters typed as two characters' => ["Андрі\u{0438}\u{0306} Коваль", 'Андрій Коваль'];
    }

    public function testDifferentNamesHaveDifferentKeys(): void
    {
        self::assertNotSame(PartyName::personKey('Ігор Савчук'), PartyName::personKey('Ігор Савченко'));
        self::assertNotSame(PartyName::companyKey('Вигаданий Лис'), PartyName::companyKey('Вигаданий Ліс Плюс'));
    }

    public function testASurnameThatLooksLikeAPatronymicStays(): void
    {
        self::assertSame(PartyName::personKey('Іван Захарович'), PartyName::personKey('Захарович Іван'));
        self::assertNotNull(PartyName::personKey('Іван Захарович'));
    }

    public function testOneWordIsNotEnoughForAPerson(): void
    {
        self::assertNull(PartyName::personKey('Олена'));
        self::assertNotNull(PartyName::companyKey('Ромашка'));
    }

    public function testNothingToCompareGivesNoKey(): void
    {
        self::assertNull(PartyName::companyKey(''));
        self::assertNull(PartyName::companyKey(' «» '));
    }
}
