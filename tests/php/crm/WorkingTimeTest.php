<?php

declare(strict_types=1);

namespace LegalOpsLab\Tests\Crm;

use DateTimeImmutable;
use Espo\Modules\Legal\Domain\WorkingTime;
use PHPUnit\Framework\TestCase;

final class WorkingTimeTest extends TestCase
{
    public function testContinuesOnTheNextWorkingDay(): void
    {
        $fridayEveningAndMonday = [
            $this->interval('2026-12-18 16:00', '2026-12-18 18:00'),
            $this->interval('2026-12-21 09:00', '2026-12-21 18:00'),
        ];

        self::assertEquals(
            new DateTimeImmutable('2026-12-21 11:00'),
            WorkingTime::after($fridayEveningAndMonday, 4 * 60),
        );
    }

    public function testATimeThatEndsWithTheDayDoesNotMoveToTheNextOne(): void
    {
        self::assertEquals(
            new DateTimeImmutable('2026-12-18 18:00'),
            WorkingTime::after([$this->interval('2026-12-18 14:00', '2026-12-18 18:00')], 4 * 60),
        );
    }

    public function testNoAnswerWhenTheIntervalsAreTooShort(): void
    {
        self::assertNull(WorkingTime::after([$this->interval('2026-12-18 17:00', '2026-12-18 18:00')], 61));
        self::assertNull(WorkingTime::after([], 1));
    }

    private function interval(string $start, string $end): array
    {
        return [new DateTimeImmutable($start), new DateTimeImmutable($end)];
    }
}
