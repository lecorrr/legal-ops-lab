<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Setup;

use Espo\ORM\Entity;
use Espo\ORM\EntityManager;

class Records
{
    public function __construct(private EntityManager $entityManager) {}

    /**
     * Creates the record found by $key, or brings it to the given values.
     *
     * @param array<string, mixed> $key
     * @param array<string, mixed> $values
     * @return array{Entity, bool} The record and whether anything was written.
     */
    public function ensure(string $entityType, array $key, array $values = []): array
    {
        $repository = $this->entityManager->getRDBRepository($entityType);
        $record = $repository->where($key)->findOne() ?? $repository->getNew();
        $record->setMultiple($record->isNew() ? [...$key, ...$values] : $values);

        $isChanged = $record->isNew() || array_filter(
            array_keys($values),
            static fn(string $attribute): bool => $record->isAttributeChanged($attribute),
        ) !== [];

        if ($isChanged) {
            $this->entityManager->saveEntity($record);
        }

        return [$record, $isChanged];
    }

    /**
     * Creates the record only when it is not there, so that later edits in the CRM stay.
     *
     * @param array<string, mixed> $key
     * @param array<string, mixed> $values
     * @return array{Entity, bool}
     */
    public function createMissing(string $entityType, array $key, array $values = []): array
    {
        $record = $this->entityManager->getRDBRepository($entityType)->where($key)->findOne();

        return $record === null ? $this->ensure($entityType, $key, $values) : [$record, false];
    }
}
