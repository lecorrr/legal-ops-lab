<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Intake;

use Espo\Core\Utils\Language;
use Espo\Modules\Crm\Entities\Account;
use Espo\Modules\Crm\Entities\Contact;
use Espo\Modules\Legal\Domain\PartyName;
use Espo\Modules\Legal\Entities\Inquiry;
use Espo\Modules\Legal\Entities\MatterParty;
use Espo\ORM\EntityManager;

/**
 * Two questions a law firm answers before it talks to a new person: is the sender on the other
 * side of one of our matters, and is the other side they name a client of ours.
 *
 * Closed matters count too, because the duty to a former client does not end with the matter.
 * The check only finds names to look at; a person decides whether there is a conflict.
 */
class ConflictChecker
{
    public function __construct(
        private EntityManager $entityManager,
        private Language $defaultLanguage,
    ) {}

    public function check(Inquiry $inquiry): ConflictReport
    {
        $sender = array_filter([
            $inquiry->text('name') => PartyName::personKey($inquiry->text('name')),
            $inquiry->text('company') => PartyName::companyKey($inquiry->text('company')),
        ]);
        $otherSide = array_filter([
            $inquiry->text('opposingParty') => PartyName::companyKey($inquiry->text('opposingParty')),
        ]);

        if ($sender === [] && $otherSide === []) {
            return new ConflictReport(Inquiry::CONFLICT_NOT_CHECKED, $this->message('conflictNothingToCheck'));
        }

        $findings = [
            ...$this->findSenderAmongOpposingParties(array_values($sender)),
            ...$this->findOtherSideAmongClients(array_values($otherSide)),
        ];

        $lines = [
            ...array_values(array_unique($findings)),
            $this->message('conflictChecked', ['names' => implode(', ', [...array_keys($sender), ...array_keys($otherSide)])]),
        ];

        if ($otherSide === []) {
            $lines[] = $this->message('conflictNoOtherSide');
        }

        return new ConflictReport(
            $findings === [] ? Inquiry::CONFLICT_CLEAR : Inquiry::CONFLICT_REVIEW,
            implode("\n", $lines),
        );
    }

    /**
     * @param list<string> $keys
     * @return list<string>
     */
    private function findSenderAmongOpposingParties(array $keys): array
    {
        return $this->findMatterParties($keys, MatterParty::ROLE_OPPOSING, 'conflictSenderIsOpposing');
    }

    /**
     * @param list<string> $keys
     * @return list<string>
     */
    private function findOtherSideAmongClients(array $keys): array
    {
        $findings = $this->findMatterParties($keys, MatterParty::ROLE_CLIENT, 'conflictOtherSideIsClient');

        if ($keys === []) {
            return $findings;
        }

        foreach ([Account::ENTITY_TYPE, Contact::ENTITY_TYPE] as $entityType) {
            $records = $this->entityManager
                ->getRDBRepository($entityType)
                ->where(['conflictKey' => $keys])
                ->find();

            foreach ($records as $record) {
                $findings[] = $this->message('conflictOtherSideIsKnown', ['name' => (string) $record->get('name')]);
            }
        }

        return $findings;
    }

    /**
     * @param list<string> $keys
     * @return list<string>
     */
    private function findMatterParties(array $keys, string $role, string $message): array
    {
        if ($keys === []) {
            return [];
        }

        $parties = $this->entityManager
            ->getRDBRepositoryByClass(MatterParty::class)
            ->where(['conflictKey' => $keys, 'role' => $role])
            ->find();

        $findings = [];

        foreach ($parties as $party) {
            $matter = $this->entityManager->getEntityById('Matter', (string) $party->get('matterId'));

            if ($matter !== null) {
                $findings[] = $this->message($message, [
                    'name' => (string) $party->get('name'),
                    'matter' => (string) $matter->get('number'),
                ]);
            }
        }

        return $findings;
    }

    /**
     * @param array<string, string> $values
     */
    private function message(string $label, array $values = []): string
    {
        $text = $this->defaultLanguage->translateLabel($label, 'messages', Inquiry::ENTITY_TYPE);

        foreach ($values as $name => $value) {
            $text = str_replace('{' . $name . '}', $value, $text);
        }

        return $text;
    }
}
