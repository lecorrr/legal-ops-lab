<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Classes\Acl\MatterParty;

use Espo\Core\Acl\OwnershipOwnChecker;
use Espo\Core\AclManager;
use Espo\Entities\User;
use Espo\Modules\Legal\Entities\MatterParty;
use Espo\ORM\Entity;
use Espo\ORM\EntityManager;

/**
 * A party belongs to whoever is responsible for its matter.
 *
 * @implements OwnershipOwnChecker<MatterParty>
 */
class OwnershipChecker implements OwnershipOwnChecker
{
    public function __construct(
        private AclManager $aclManager,
        private EntityManager $entityManager,
    ) {}

    public function checkOwn(User $user, Entity $entity): bool
    {
        $matterId = $entity->get('matterId');
        $matter = $matterId ? $this->entityManager->getEntityById('Matter', $matterId) : null;

        return $matter !== null && $this->aclManager->checkOwnershipOwn($user, $matter);
    }
}
