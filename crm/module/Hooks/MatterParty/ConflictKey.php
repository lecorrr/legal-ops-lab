<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Hooks\MatterParty;

use Espo\Core\Hook\Hook\BeforeSave;
use Espo\Modules\Legal\Domain\PartyName;
use Espo\Modules\Legal\Entities\MatterParty;
use Espo\ORM\Entity;
use Espo\ORM\Repository\Option\SaveOptions;

/**
 * @implements BeforeSave<MatterParty>
 */
class ConflictKey implements BeforeSave
{
    public function beforeSave(Entity $entity, SaveOptions $options): void
    {
        $name = (string) $entity->get('name');
        $isPerson = $entity->get('kind') === MatterParty::KIND_PERSON;

        $entity->set('conflictKey', $isPerson ? PartyName::personKey($name) : PartyName::companyKey($name));
    }
}
