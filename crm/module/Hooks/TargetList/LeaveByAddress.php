<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Hooks\TargetList;

use Espo\Entities\EmailAddress;
use Espo\Entities\User;
use Espo\Modules\Crm\Entities\Account;
use Espo\Modules\Crm\Entities\Contact;
use Espo\Modules\Crm\Entities\Lead;
use Espo\Modules\Crm\Entities\TargetList;
use Espo\ORM\EntityManager;
use Espo\Repositories\EmailAddress as EmailAddressRepository;

/**
 * Whoever leaves a list leaves it with their address. EspoCRM takes one card off the list, but a
 * client can have two, a lead and the contact made of it, and the next letter would come to the
 * same address because of the other one.
 */
class LeaveByAddress
{
    private const CARDS = [
        'leads' => Lead::ENTITY_TYPE,
        'contacts' => Contact::ENTITY_TYPE,
        'accounts' => Account::ENTITY_TYPE,
        'users' => User::ENTITY_TYPE,
    ];

    public function __construct(private EntityManager $entityManager) {}

    /**
     * @param array<string, mixed> $options
     * @param array{targetType: string, targetId: string} $data
     */
    public function afterOptOut(TargetList $list, array $options, array $data): void
    {
        /** @var EmailAddressRepository $addresses */
        $addresses = $this->entityManager->getRepository(EmailAddress::ENTITY_TYPE);
        $card = $this->entityManager->getEntityById($data['targetType'], $data['targetId']);
        $address = $addresses->getByAddress((string) $card?->get('emailAddress'));

        if ($address === null) {
            return;
        }

        foreach (self::CARDS as $link => $entityType) {
            $listed = $this->entityManager->getRelation($list, $link);

            foreach ($addresses->getEntityListByAddressId($address->getId(), $card, $entityType) as $other) {
                if ($listed->isRelated($other)) {
                    $listed->updateColumns($other, ['optedOut' => true]);
                }
            }
        }
    }
}
