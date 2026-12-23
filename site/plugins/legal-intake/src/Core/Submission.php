<?php

declare(strict_types=1);

namespace LegalIntake\Core;

use DateTimeImmutable;
use DateTimeZone;

final readonly class Submission
{
    /**
     * @param array<string, string> $values Checked values of the form's fields.
     */
    public function __construct(
        public Form $form,
        public string $language,
        public array $values,
        public Origin $origin,
        public string $consentVersion,
        public DateTimeImmutable $submittedAt,
    ) {}

    public function email(): string
    {
        return $this->values['email'] ?? '';
    }

    /** Equal for two submissions that say the same, whenever they were sent. */
    public function fingerprint(): string
    {
        return hash('sha256', (string) json_encode([$this->form->value, $this->language, $this->values]));
    }

    /**
     * What the CRM's API takes for this form.
     *
     * @return array<string, string>
     */
    public function toCrm(string $id): array
    {
        return $this->form === Form::News
            ? ['emailAddress' => $this->email(), 'newsConsent' => $this->consentVersion]
            : $this->toInquiry($id);
    }

    /**
     * Empty fields are left out.
     *
     * @return array<string, string>
     */
    private function toInquiry(string $id): array
    {
        $time = $this->submittedAt->setTimezone(new DateTimeZone('UTC'))->format('Y-m-d H:i:s');

        return array_filter([
            'externalId' => $id,
            'channel' => 'Website',
            'form' => $this->form->value,
            'language' => $this->language,
            'name' => $this->values['name'] ?? '',
            'email' => $this->email(),
            'phone' => $this->values['phone'] ?? '',
            'company' => $this->values['company'] ?? '',
            'practiceAreaCode' => $this->values['practice'] ?? '',
            'opposingParty' => $this->values['other_side'] ?? '',
            'message' => $this->values['message'] ?? '',
            'preferredTime' => $this->values['call_time'] ?? '',
            'page' => $this->origin->page,
            'referrer' => $this->origin->referrer,
            'utmSource' => $this->origin->utmSource,
            'utmMedium' => $this->origin->utmMedium,
            'utmCampaign' => $this->origin->utmCampaign,
            'consentVersion' => $this->consentVersion,
            'consentAt' => $time,
            'submittedAt' => $time,
        ], static fn(string $value): bool => $value !== '');
    }
}
