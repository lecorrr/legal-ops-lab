<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Setup;

use Espo\Core\Utils\PasswordHash;
use Espo\Entities\Role;
use Espo\Entities\User;
use Espo\Modules\Crm\Entities\Account;
use Espo\Modules\Legal\Entities\MatterParty;
use Espo\ORM\Entity;
use Espo\ORM\EntityManager;
use Generator;
use RuntimeException;

/**
 * Invented staff, clients and matters, so that the inbox and the conflict check have
 * something to work with. Not for a CRM with real data.
 */
class Demo
{
    public function __construct(
        private Records $records,
        private EntityManager $entityManager,
        private PasswordHash $passwordHash,
    ) {}

    /**
     * @return Generator<string>
     */
    public function run(): Generator
    {
        $demo = Resource::json('demo');
        $password = $this->passwordHash->hash(Resource::secret('LEGAL_DEMO_PASSWORD_FILE'));

        foreach ($demo['staff'] as $person) {
            yield from $this->person($person, $password);
        }

        foreach ($demo['matters'] as $matter) {
            yield from $this->matter($matter);
        }
    }

    /**
     * @param array<string, mixed> $person
     * @return Generator<string>
     */
    private function person(array $person, string $password): Generator
    {
        [$user, $isCreated] = $this->records->createMissing(User::ENTITY_TYPE, ['userName' => $person['userName']], [
            'firstName' => $person['firstName'],
            'lastName' => $person['lastName'],
            'emailAddress' => "{$person['userName']}@fictio.test",
            'password' => $password,
        ]);

        if (!$isCreated) {
            return;
        }

        $this->entityManager->getRelation($user, 'roles')->relate($this->find(Role::ENTITY_TYPE, 'name', $person['role']));

        foreach ($person['areas'] as $code) {
            $area = $this->find('PracticeArea', 'code', $code);
            $area->set('assignedUserId', $user->getId());
            $this->entityManager->saveEntity($area);
        }

        yield "{$person['firstName']} {$person['lastName']}";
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
