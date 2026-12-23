<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Classes\RecordHooks\MassEmail;

use Espo\Core\Exceptions\Error\Body;
use Espo\Core\Exceptions\Forbidden;
use Espo\Core\Record\DeleteParams;
use Espo\Core\Record\Hook\DeleteHook;
use Espo\Modules\Crm\Entities\EmailQueueItem;
use Espo\Modules\Crm\Entities\MassEmail;
use Espo\ORM\Entity;
use Espo\ORM\EntityManager;

/**
 * A mailing that somebody has received stays. Its letters have links to leave, and EspoCRM would
 * forget them together with it.
 *
 * @implements DeleteHook<MassEmail>
 */
class KeepLinks implements DeleteHook
{
    public function __construct(private EntityManager $entityManager) {}

    public function process(Entity $entity, DeleteParams $params): void
    {
        $sent = $this->entityManager
            ->getRDBRepositoryByClass(EmailQueueItem::class)
            ->where(['massEmailId' => $entity->getId(), 'status' => EmailQueueItem::STATUS_SENT])
            ->findOne();

        if ($sent !== null) {
            throw Forbidden::createWithBody(
                'The letters of this mailing have links to it.',
                Body::create()->withMessageTranslation('sentMailingStays', MassEmail::ENTITY_TYPE),
            );
        }
    }
}
