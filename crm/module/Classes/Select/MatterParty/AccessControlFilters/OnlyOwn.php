<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Classes\Select\MatterParty\AccessControlFilters;

use Espo\Core\Select\AccessControl\Filter;
use Espo\Entities\User;
use Espo\ORM\Query\SelectBuilder;

class OnlyOwn implements Filter
{
    public function __construct(private User $user) {}

    public function apply(SelectBuilder $queryBuilder): void
    {
        $queryBuilder
            ->leftJoin('matter', 'matterAccess')
            ->where(['matterAccess.assignedUserId' => $this->user->getId()]);
    }
}
