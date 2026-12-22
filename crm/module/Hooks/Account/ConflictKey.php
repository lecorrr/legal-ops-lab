<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Hooks\Account;

use Espo\Core\Hook\Hook\BeforeSave;
use Espo\Modules\Crm\Entities\Account;
use Espo\Modules\Legal\Domain\PartyName;
use Espo\ORM\Entity;
use Espo\ORM\Repository\Option\SaveOptions;

/**
 * @implements BeforeSave<Account>
 */
class ConflictKey implements BeforeSave
{
    public function beforeSave(Entity $entity, SaveOptions $options): void
    {
        $entity->set('conflictKey', PartyName::companyKey((string) $entity->get('name')));
    }
}
