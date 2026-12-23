<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Staff;

use Espo\Core\ORM\Repository\Option\SaveOption;
use Espo\ORM\EntityManager;

/**
 * Gives a colleague's clients, practices and unfinished work to somebody else. What is finished
 * keeps the name of the one who did it.
 */
class Handover
{
    private const RECORDS = [
        'PracticeArea' => [],
        'Inquiry' => ['status' => ['New', 'In Progress']],
        'Lead' => ['status!=' => ['Converted', 'Recycled', 'Dead']],
        'Matter' => ['status!=' => ['Closed']],
        'Task' => ['status!=' => ['Completed', 'Canceled']],
        'Meeting' => ['status' => ['Planned']],
        'Call' => ['status' => ['Planned']],
        'Account' => [],
        'Contact' => [],
    ];

    public function __construct(private EntityManager $entityManager) {}

    /**
     * @return array<string, int> How many records of each kind have changed hands.
     */
    public function run(string $fromId, ?string $toId): array
    {
        $numbers = [];

        foreach (self::RECORDS as $entityType => $where) {
            $records = $this->entityManager
                ->getRDBRepository($entityType)
                ->where(['assignedUserId' => $fromId, ...$where])
                ->find();

            foreach ($records as $record) {
                $record->set('assignedUserId', $toId);
                // A mail for each of them would bury the ones that matter.
                $this->entityManager->saveEntity($record, [SaveOption::NO_NOTIFICATIONS => true]);
                $numbers[$entityType] = ($numbers[$entityType] ?? 0) + 1;
            }
        }

        return $numbers;
    }
}
