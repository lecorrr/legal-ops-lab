<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Hooks\TargetList;

use Espo\Entities\Note;
use Espo\Modules\Crm\Entities\TargetList;
use Espo\ORM\EntityManager;

/**
 * Notes on a person's card when they agreed to the news and when they had enough. Which text they
 * agreed to is in the log of the web form (Administration, Lead Capture).
 */
class NoteConsent
{
    public function __construct(private EntityManager $entityManager) {}

    /**
     * @param array<string, mixed> $options
     * @param array{targetType: string, targetId: string} $data
     */
    public function afterOptIn(TargetList $list, array $options, array $data): void
    {
        $this->note($data, "Підтвердили, що хочуть отримувати «{$list->get('name')}».");
    }

    /**
     * @param array<string, mixed> $options
     * @param array{targetType: string, targetId: string} $data
     */
    public function afterOptOut(TargetList $list, array $options, array $data): void
    {
        $this->note($data, "Відмовилися від «{$list->get('name')}».");
    }

    /**
     * @param array<string, mixed> $options
     * @param array{targetType: string, targetId: string} $data
     */
    public function afterCancelOptOut(TargetList $list, array $options, array $data): void
    {
        $this->note($data, "Знову хочуть отримувати «{$list->get('name')}».");
    }

    /**
     * @param array{targetType: string, targetId: string} $data
     */
    private function note(array $data, string $text): void
    {
        $this->entityManager->createEntity(Note::ENTITY_TYPE, [
            'type' => Note::TYPE_POST,
            'post' => $text,
            'parentType' => $data['targetType'],
            'parentId' => $data['targetId'],
        ]);
    }
}
