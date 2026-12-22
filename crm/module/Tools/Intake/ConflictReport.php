<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Intake;

use Espo\Modules\Legal\Entities\Inquiry;

final readonly class ConflictReport
{
    /**
     * @param Inquiry::CONFLICT_* $status
     */
    public function __construct(
        public string $status,
        public string $details,
    ) {}

    public function needsReview(): bool
    {
        return $this->status === Inquiry::CONFLICT_REVIEW;
    }
}
