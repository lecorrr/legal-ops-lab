<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Intake;

use Espo\Core\Field\DateTime;
use Espo\Modules\Legal\Entities\Inquiry;

class InquiryReceiver
{
    private const DEFAULT_RESPONSE_HOURS = 4;

    public function __construct(
        private PracticeAreas $practiceAreas,
        private ConflictChecker $conflictChecker,
        private ResponseDeadline $responseDeadline,
        private SenderLinker $senderLinker,
    ) {}

    public function receive(Inquiry $inquiry): void
    {
        $area = $this->practiceAreas->forInquiry($inquiry);
        $report = $this->conflictChecker->check($inquiry);
        $responseHours = $area?->get('responseHours') ?? self::DEFAULT_RESPONSE_HOURS;

        $inquiry->set([
            'practiceAreaId' => $area?->getId(),
            'practiceAreaName' => $area?->get('name'),
            'conflictStatus' => $report->status,
            'conflictDetails' => $report->details,
            'responseDueAt' => $this->responseDeadline->after(DateTime::createNow(), $responseHours)->toString(),
        ]);

        $currentOwnerId = $this->senderLinker->linkKnownSender($inquiry);

        if (!$this->hasChosenOwner($inquiry)) {
            $intakeManagerId = $this->practiceAreas->general()?->get('assignedUserId');

            // A lawyer who has read what the other side wrote may have to give up the matter.
            // Until the conflict is settled, only the intake manager gets the inquiry.
            $ownerId = $report->needsReview()
                ? $intakeManagerId
                : $currentOwnerId ?? $area?->get('assignedUserId') ?? $intakeManagerId;

            $inquiry->set('assignedUserId', $ownerId);
        }

        if ($inquiry->get('contactId') === null && $inquiry->get('leadId') === null) {
            $this->senderLinker->createLead($inquiry);
        }
    }

    /** EspoCRM assigns what the website sends to the website's own account, which nobody reads. */
    private function hasChosenOwner(Inquiry $inquiry): bool
    {
        return $inquiry->get('assignedUserId') !== null
            && $inquiry->get('channel') !== Inquiry::CHANNEL_WEBSITE;
    }
}
