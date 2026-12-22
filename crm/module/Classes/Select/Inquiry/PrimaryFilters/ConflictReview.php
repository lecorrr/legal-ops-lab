<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Classes\Select\Inquiry\PrimaryFilters;

use Espo\Core\Select\Primary\Filter;
use Espo\ORM\Query\Part\Condition as Cond;
use Espo\ORM\Query\SelectBuilder;

class ConflictReview implements Filter
{
    public function apply(SelectBuilder $queryBuilder): void
    {
        $queryBuilder->where(Cond::equal(Cond::column('conflictStatus'), 'Review'));
    }
}
