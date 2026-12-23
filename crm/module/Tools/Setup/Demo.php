<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Setup;

use Espo\Entities\EmailTemplate;
use Espo\Modules\Crm\Entities\Account;
use Espo\Modules\Crm\Entities\Campaign;
use Espo\Modules\Crm\Entities\MassEmail;
use Espo\Modules\Crm\Entities\TargetList;
use Espo\Modules\Legal\Entities\MatterParty;
use Espo\ORM\Entity;
use Espo\ORM\EntityManager;
use Generator;
use RuntimeException;

/**
 * Invented clients and matters, so that the conflict check has something to work with, and an issue
 * of the news that waits to be sent. The matters go to whoever has the practice. Not for a CRM with
 * real data.
 */
class Demo
{
    public function __construct(
        private Records $records,
        private EntityManager $entityManager,
    ) {}

    /**
     * @return Generator<string>
     */
    public function run(): Generator
    {
        foreach (Resource::json('demo')['matters'] as $matter) {
            yield from $this->matter($matter);
        }

        yield from $this->issue(Resource::json('demo')['issue']);
    }

    /**
     * @return Generator<string>
     */
    private function issue(string $name): Generator
    {
        $news = Resource::json('news');
        [$issue, $isCreated] = $this->records->createMissing(Campaign::ENTITY_TYPE, ['name' => $name], [
            'type' => Campaign::TYPE_NEWSLETTER,
            'status' => 'Planning',
            'telegramText' => News::sample('txt'),
        ]);

        if (!$isCreated) {
            return;
        }

        $list = $this->find(TargetList::ENTITY_TYPE, 'name', $news['list']);
        $letter = $this->entityManager->createEntity(MassEmail::ENTITY_TYPE, [
            'name' => $name,
            'status' => MassEmail::STATUS_DRAFT,
            'campaignId' => $issue->getId(),
            'emailTemplateId' => $this->find(EmailTemplate::ENTITY_TYPE, 'name', $news['sample']['name'])->getId(),
        ]);

        $this->entityManager->getRelation($issue, 'targetLists')->relate($list);
        $this->entityManager->getRelation($letter, 'targetLists')->relate($list);

        yield $name;
    }

    /**
     * @param array<string, mixed> $data
     * @return Generator<string>
     */
    private function matter(array $data): Generator
    {
        $area = $this->find('PracticeArea', 'code', $data['area']);
        $ownerId = $area->get('assignedUserId');

        [$client] = $this->records->createMissing(Account::ENTITY_TYPE, ['name' => $data['client']], [
            'type' => 'Customer',
            'assignedUserId' => $ownerId,
        ]);
        [$matter, $isCreated] = $this->records->createMissing('Matter', ['name' => $data['name']], [
            'practiceAreaId' => $area->getId(),
            'accountId' => $client->getId(),
            'assignedUserId' => $ownerId,
        ]);

        if (!$isCreated) {
            return;
        }

        foreach ($data['parties'] as $party) {
            $this->entityManager->createEntity(MatterParty::ENTITY_TYPE, [...$party, 'matterId' => $matter->getId()]);
        }

        yield (string) $matter->get('name');
    }

    private function find(string $entityType, string $field, string $value): Entity
    {
        return $this->entityManager->getRDBRepository($entityType)->where([$field => $value])->findOne()
            ?? throw new RuntimeException("$entityType '$value' is not in the CRM: run legal:setup first.");
    }
}
