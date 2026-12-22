<?php

declare(strict_types=1);

namespace LegalOpsLab\Tests\Intake;

use LegalIntake\Core\PhoneNumber;
use PHPUnit\Framework\TestCase;

final class PhoneNumberTest extends TestCase
{
    /** @dataProvider numbers */
    public function testBringsANumberToTheInternationalForm(string $typed, string $expected): void
    {
        self::assertSame($expected, PhoneNumber::normalize($typed));
    }

    public function numbers(): iterable
    {
        yield 'local' => ['067 123 45 67', '+380671234567'];
        yield 'local with punctuation' => ['(067) 123-45-67', '+380671234567'];
        yield 'country code without a plus' => ['380671234567', '+380671234567'];
        yield 'international' => ['+38 (067) 123-45-67', '+380671234567'];
        yield 'foreign' => ['+48 22 123 45 67', '+48221234567'];
        yield 'foreign with 00' => ['0048 22 123 45 67', '+48221234567'];
    }

    /** @dataProvider notNumbers */
    public function testRefusesWhatCannotBeANumber(string $typed): void
    {
        self::assertNull(PhoneNumber::normalize($typed));
    }

    public function notNumbers(): iterable
    {
        yield 'words' => ['call me'];
        yield 'too short' => ['+1234567'];
        yield 'too long' => ['+1234567890123456'];
        yield 'local with a digit missing' => ['067 123 45 6'];
        yield 'foreign without a country code' => ['22 123 45 67'];
        yield 'letters inside' => ['+38067ABC4567'];
        yield 'empty' => [''];
    }
}
