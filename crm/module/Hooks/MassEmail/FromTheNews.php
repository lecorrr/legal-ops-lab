<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Hooks\MassEmail;

use Espo\Core\Hook\Hook\BeforeSave;
use Espo\Entities\InboundEmail;
use Espo\Modules\Crm\Entities\MassEmail;
use Espo\Modules\Legal\Tools\Setup\Resource;
use Espo\ORM\Entity;
use Espo\ORM\EntityManager;
use Espo\ORM\Repository\Option\SaveOptions;

/**
 * A mailing leaves from the address of the news, unless its author has chosen another account.
 * EspoCRM would take the CRM's own, whose answers nobody expects.
 *
 * @implements BeforeSave<MassEmail>
 */
class FromTheNews implements BeforeSave
{
    public function __construct(private EntityManager $entityManager) {}

    public function beforeSave(Entity $entity, SaveOptions $options): void
    {
        if ($entity->get('inboundEmailId') !== null) {
            return;
        }

        $account = $this->entityManager
            ->getRDBRepositoryByClass(InboundEmail::class)
            ->where(['emailAddress' => Resource::variable('LEGAL_NEWS_FROM')])
            ->findOne();

        if ($account !== null) {
            $entity->set([
                'inboundEmailId' => $account->getId(),
                'fromAddress' => $account->getEmailAddress(),
                'fromName' => $account->getFromName(),
            ]);
        }
    }
}
