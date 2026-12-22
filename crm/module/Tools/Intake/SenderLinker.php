<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Intake;

use Espo\Core\ORM\Repository\Option\SaveOption;
use Espo\Modules\Crm\Entities\Contact;
use Espo\Modules\Crm\Entities\Lead;
use Espo\Modules\Legal\Domain\PersonName;
use Espo\Modules\Legal\Entities\Inquiry;
use Espo\ORM\EntityManager;

/**
 * Links an inquiry to the person who sent it: a client's contact, a lead the firm is already
 * talking to, or a new lead.
 */
class SenderLinker
{
    private const CLOSED_LEAD_STATUSES = [Lead::STATUS_CONVERTED, Lead::STATUS_DEAD, 'Recycled'];

    /** Numbers outside this format stay on the inquiry only; the lead's phone field refuses them. */
    private const INTERNATIONAL_PHONE = '/^\+\d{8,15}$/';

    public function __construct(private EntityManager $entityManager) {}

    /**
     * @return ?string The user who already works with the sender, if there is one.
     */
    public function linkKnownSender(Inquiry $inquiry): ?string
    {
        $address = $this->answerAddress($inquiry);

        if ($address === []) {
            return null;
        }

        $contact = $this->findContact($address);

        if ($contact !== null) {
            $inquiry->set('contactId', $contact->getId());

            return $contact->get('assignedUserId');
        }

        $lead = $this->findOpenLead($address);

        if ($lead !== null) {
            $inquiry->set('leadId', $lead->getId());

            return $lead->get('assignedUserId');
        }

        return null;
    }

    /** The owner hears about the inquiry; a second message about its lead would only repeat it. */
    public function createLead(Inquiry $inquiry): void
    {
        $name = PersonName::split($inquiry->text('name'));
        $phone = $inquiry->text('phone');
        $assignedUserId = $inquiry->get('assignedUserId');

        $lead = $this->entityManager->createEntity(Lead::ENTITY_TYPE, [
            'firstName' => $name->first,
            'lastName' => $name->last,
            'accountName' => $inquiry->text('company'),
            'emailAddress' => $inquiry->text('email') ?: null,
            'phoneNumber' => preg_match(self::INTERNATIONAL_PHONE, $phone) === 1 ? $phone : null,
            'language' => $inquiry->text('language'),
            'practiceAreaId' => $inquiry->get('practiceAreaId'),
            'source' => $inquiry->get('channel') === Inquiry::CHANNEL_WEBSITE ? 'Web Site' : '',
            'status' => $assignedUserId === null ? Lead::STATUS_NEW : Lead::STATUS_ASSIGNED,
            'assignedUserId' => $assignedUserId,
        ], [SaveOption::NO_NOTIFICATIONS => true]);

        $inquiry->set('leadId', $lead->getId());
    }

    /**
     * The address that the answer goes to says who the sender is: the e-mail address or, when
     * only a call was asked for, the phone number. Somebody who gives a client's number and an
     * address of their own therefore stays a stranger and does not land in the client's file.
     *
     * @return array<string, string>
     */
    private function answerAddress(Inquiry $inquiry): array
    {
        return match (true) {
            $inquiry->text('email') !== '' => ['emailAddress' => $inquiry->text('email')],
            $inquiry->text('phone') !== '' => ['phoneNumber' => $inquiry->text('phone')],
            default => [],
        };
    }

    /**
     * @param array<string, string> $address
     */
    private function findContact(array $address): ?Contact
    {
        return $this->entityManager
            ->getRDBRepositoryByClass(Contact::class)
            ->where($address)
            ->findOne();
    }

    /**
     * @param array<string, string> $address
     */
    private function findOpenLead(array $address): ?Lead
    {
        return $this->entityManager
            ->getRDBRepositoryByClass(Lead::class)
            ->where([...$address, 'status!=' => self::CLOSED_LEAD_STATUSES])
            ->order('createdAt', 'DESC')
            ->findOne();
    }
}
