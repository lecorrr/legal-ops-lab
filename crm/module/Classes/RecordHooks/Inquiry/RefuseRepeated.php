<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Classes\RecordHooks\Inquiry;

use Espo\Core\Exceptions\ConflictSilent;
use Espo\Core\Record\CreateParams;
use Espo\Core\Record\Hook\CreateHook;
use Espo\Modules\Legal\Entities\Inquiry;
use Espo\ORM\Entity;
use Espo\ORM\EntityManager;

/**
 * The website sends an inquiry again when it did not get an answer. "409 Conflict" tells it
 * that the first one arrived.
 *
 * EspoCRM's own duplicate check does not help here: it only finds records the caller may
 * read, and the website may read none.
 *
 * @implements CreateHook<Inquiry>
 */
class RefuseRepeated implements CreateHook
{
    public function __construct(private EntityManager $entityManager) {}

    public function process(Entity $entity, CreateParams $params): void
    {
        $externalId = $entity->text('externalId');

        if ($externalId === '') {
            return;
        }

        $isRepeated = $this->entityManager
            ->getRDBRepositoryByClass(Inquiry::class)
            ->where(['externalId' => $externalId])
            ->findOne() !== null;

        if ($isRepeated) {
            throw ConflictSilent::createWithBody('inquiryRepeated', 'The inquiry has already been received.');
        }
    }
}
