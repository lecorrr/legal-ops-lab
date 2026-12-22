<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Intake;

use DateTimeImmutable;
use Espo\Core\Field\DateTime;
use Espo\Modules\Legal\Domain\WorkingTime;
use Espo\Tools\WorkingTime\Calendar;
use Espo\Tools\WorkingTime\CalendarFactory;
use Espo\Tools\WorkingTime\Extractor;
use Generator;

/**
 * Counts the time to answer in the firm's own working hours, taken from the working time
 * calendar in the CRM, so a request sent on Friday evening is due on Monday.
 */
class ResponseDeadline
{
    private const SEARCH_DAYS = 31;

    public function __construct(
        private CalendarFactory $calendarFactory,
        private Extractor $extractor,
    ) {}

    public function after(DateTime $start, int $workingHours): DateTime
    {
        $calendar = $this->calendarFactory->createGlobal();
        $deadline = $calendar->isAvailable()
            ? WorkingTime::after($this->workingIntervals($calendar, $start), $workingHours * 60)
            : null;

        return $deadline === null ? $start->addHours($workingHours) : DateTime::fromDateTime($deadline);
    }

    /**
     * Asks for one day at a time: the extractor looks up holidays only around the start of the
     * period it is given.
     *
     * @return Generator<array{DateTimeImmutable, DateTimeImmutable}>
     */
    private function workingIntervals(Calendar $calendar, DateTime $start): Generator
    {
        $from = $start->withTimezone($calendar->getTimezone());

        for ($day = 0; $day < self::SEARCH_DAYS; $day++) {
            $nextDay = $from->withTime(0, 0)->addDays(1);

            foreach ($this->extractor->extract($calendar, $from, $nextDay) as [$begin, $end]) {
                yield [$begin->toDateTime(), $end->toDateTime()];
            }

            $from = $nextDay;
        }
    }
}
