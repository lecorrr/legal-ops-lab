<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Hooks\Contact;

use Espo\Core\Hook\Hook\BeforeSave;
use Espo\Modules\Crm\Entities\Contact;
use Espo\Modules\Legal\Domain\PartyName;
use Espo\ORM\Entity;
use Espo\ORM\Repository\Option\SaveOptions;

/**
 * @implements BeforeSave<Contact>
 */
class ConflictKey implements BeforeSave
{
    public function beforeSave(Entity $entity, SaveOptions $options): void
    {
        $entity->set('conflictKey', PartyName::personKey($entity->get('firstName') . ' ' . $entity->get('lastName')));
    }
}
