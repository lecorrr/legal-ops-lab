<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\Outcome;
use LegalIntake\Core\Vault;
use RuntimeException;

/** Moves requests from the queue to the CRM and tells someone when they do not get there. */
final readonly class Delivery
{
    private const BATCH_SIZE = 20;
    private const TIMEOUT_SECONDS = 15;

    /** The visitor waits for the first attempt, so it gets less time. */
    private const FIRST_TIMEOUT_SECONDS = 3;

    private const LATE_AFTER_SECONDS = 15 * 60;
    private const ALERT_EVERY_SECONDS = 3600;
    private const ALERT_FLAG = 'legal_intake_alert_sent';

    public function __construct(
        private SubmissionTable $table,
        private CrmClient $crm,
        private Vault $vault,
        private Settings $settings,
    ) {}

    public function deliverNow(string $id): ?Outcome
    {
        return $this->deliver($id, self::FIRST_TIMEOUT_SECONDS);
    }

    /**
     * @return array<string, int> Attempts by outcome.
     */
    public function deliverDue(): array
    {
        $outcomes = array_fill_keys(array_column(Outcome::cases(), 'value'), 0);

        foreach ($this->table->dueIds(self::BATCH_SIZE) as $id) {
            $outcome = $this->deliver($id, self::TIMEOUT_SECONDS);

            if ($outcome !== null) {
                $outcomes[$outcome->value]++;
            }
        }

        $this->alertWhenStuck();

        return $outcomes;
    }

    public function isStuck(): bool
    {
        return $this->table->countWaitingLongerThan(self::LATE_AFTER_SECONDS) > 0
            || $this->table->countByStatus()[SubmissionStatus::Refused->value] > 0;
    }

    /** @return ?Outcome Null when another process is already sending the submission. */
    private function deliver(string $id, int $timeoutSeconds): ?Outcome
    {
        if (!$this->table->claim($id)) {
            return null;
        }

        $submission = $this->table->find($id);

        if ($submission === null) {
            return null;
        }

        try {
            [$outcome, $detail] = $this->crm->send(
                $submission->form,
                $this->vault->unlock($submission->payload),
                $timeoutSeconds,
            );
        } catch (RuntimeException $e) {
            [$outcome, $detail] = [Outcome::Refused, $e->getMessage()];
        }

        match ($outcome) {
            Outcome::Delivered => $this->table->markDelivered($id, $detail),
            Outcome::Retry => $this->table->postpone($id, $detail, $submission->attempts),
            Outcome::Refused => $this->table->markRefused($id, $detail),
            Outcome::Gone => $this->table->delete($id),
        };

        if ($outcome === Outcome::Retry || $outcome === Outcome::Refused) {
            error_log("Request $id ({$submission->form}) failed to reach the CRM: $detail");
        }

        return $outcome;
    }

    private function alertWhenStuck(): void
    {
        if ($this->settings->alertEmail === '' || !$this->isStuck() || get_transient(self::ALERT_FLAG) !== false) {
            return;
        }

        $counts = $this->table->countByStatus();
        $text = sprintf(
            /* translators: 1: number of waiting requests, 2: number of refused requests, 3: error, 4: link */
            __(
                "Requests from the website are not reaching the CRM.\n\nWaiting: %1\$d\nRefused by the CRM: %2\$d\nLast error: %3\$s\n\nNothing is lost: they are kept on the website and sent again on their own once the CRM answers.\n\n%4\$s",
                'legal-intake',
            ),
            $counts[SubmissionStatus::Pending->value],
            $counts[SubmissionStatus::Refused->value],
            $this->table->lastError(),
            AdminScreen::url(),
        );

        if (wp_mail($this->settings->alertEmail, __('Requests are not reaching the CRM', 'legal-intake'), $text)) {
            set_transient(self::ALERT_FLAG, time(), self::ALERT_EVERY_SECONDS);
        }
    }
}
