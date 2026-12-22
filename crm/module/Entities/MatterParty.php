<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Entities;

use Espo\Core\ORM\Entity;

class MatterParty extends Entity
{
    public const ENTITY_TYPE = 'MatterParty';

    public const KIND_PERSON = 'Person';

    public const ROLE_CLIENT = 'Client';
    public const ROLE_OPPOSING = 'Opposing Party';
}
