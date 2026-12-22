<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

/** A row of the submissions table. Times are in UTC. */
final readonly class StoredSubmission
{
    private function __construct(
        public string $id,
        public string $form,
        public string $language,
        public string $payload,
        public SubmissionStatus $status,
        public int $attempts,
        public string $lastError,
        public string $crmId,
        public string $createdAt,
        public string $nextAttemptAt,
    ) {}

    /**
     * @param array<string, ?string> $row
     */
    public static function fromRow(array $row): self
    {
        return new self(
            id: (string) $row['id'],
            form: (string) $row['form'],
            language: (string) $row['language'],
            payload: (string) $row['payload'],
            status: SubmissionStatus::from((string) $row['status']),
            attempts: (int) $row['attempts'],
            lastError: (string) $row['last_error'],
            crmId: (string) $row['crm_id'],
            createdAt: (string) $row['created_at'],
            nextAttemptAt: (string) $row['next_attempt_at'],
        );
    }
}
