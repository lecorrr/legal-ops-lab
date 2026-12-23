<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\RetrySchedule;
use RuntimeException;
use wpdb;

/** The only code that knows the submissions table. */
final readonly class SubmissionTable
{
    private const VERSION = '1';
    private const VERSION_OPTION = 'legal_intake_table_version';

    /** While one process sends a submission, others leave it alone for this long. */
    private const LEASE_SECONDS = 120;

    private string $name;

    public function __construct(private wpdb $database)
    {
        $this->name = $database->prefix . 'legal_intake_submissions';
    }

    public function createIfNeeded(): void
    {
        if (get_option(self::VERSION_OPTION) === self::VERSION) {
            return;
        }

        require_once ABSPATH . 'wp-admin/includes/upgrade.php';

        dbDelta("CREATE TABLE {$this->name} (
            id char(36) NOT NULL,
            form varchar(20) NOT NULL,
            language char(2) NOT NULL,
            payload mediumtext NOT NULL,
            fingerprint char(64) NOT NULL,
            email_fingerprint char(64) NOT NULL,
            status varchar(10) NOT NULL,
            attempts smallint unsigned NOT NULL DEFAULT 0,
            next_attempt_at datetime NULL,
            last_error varchar(255) NOT NULL DEFAULT '',
            crm_id varchar(36) NOT NULL DEFAULT '',
            created_at datetime NOT NULL,
            finished_at datetime NULL,
            PRIMARY KEY  (id),
            KEY due (status, next_attempt_at),
            KEY email_fingerprint (email_fingerprint)
        ) {$this->database->get_charset_collate()};");

        update_option(self::VERSION_OPTION, self::VERSION);
    }

    /** @return bool False when a submission with this id is already there. */
    public function add(
        string $id,
        string $form,
        string $language,
        string $payload,
        string $fingerprint,
        string $emailFingerprint,
        SubmissionStatus $status,
    ): bool {
        $sql = "INSERT IGNORE INTO {$this->name}
            (id, form, language, payload, fingerprint, email_fingerprint, status, next_attempt_at, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)";
        $now = self::time();

        return $this->execute($sql, [
            $id, $form, $language, $payload, $fingerprint, $emailFingerprint, $status->value, $now, $now,
        ]) === 1;
    }

    public function hasFingerprint(string $id, string $fingerprint): bool
    {
        return $this->value("SELECT COUNT(*) FROM {$this->name} WHERE id = %s AND fingerprint = %s", [$id, $fingerprint]) > 0;
    }

    public function find(string $id): ?StoredSubmission
    {
        return $this->rows("SELECT * FROM {$this->name} WHERE id = %s", [$id])[0] ?? null;
    }

    /**
     * Takes a waiting submission for sending. Only one of two processes that try at once gets it.
     */
    public function claim(string $id): bool
    {
        $sql = "UPDATE {$this->name} SET attempts = attempts + 1, next_attempt_at = %s
            WHERE id = %s AND status = 'pending' AND next_attempt_at <= %s";

        return $this->execute($sql, [self::time(self::LEASE_SECONDS), $id, self::time()]) === 1;
    }

    /**
     * @return list<string>
     */
    public function dueIds(int $limit): array
    {
        $sql = "SELECT * FROM {$this->name} WHERE status = 'pending' AND next_attempt_at <= %s
            ORDER BY next_attempt_at LIMIT %d";

        return array_map(
            static fn(StoredSubmission $submission): string => $submission->id,
            $this->rows($sql, [self::time(), $limit]),
        );
    }

    public function makeAllDue(): void
    {
        $this->execute("UPDATE {$this->name} SET next_attempt_at = %s WHERE status = 'pending'", [self::time()]);
    }

    public function markDelivered(string $id, string $crmId): void
    {
        $sql = "UPDATE {$this->name} SET status = 'delivered', crm_id = %s, last_error = '', finished_at = %s WHERE id = %s";

        $this->execute($sql, [$crmId, self::time(), $id]);
    }

    public function markRefused(string $id, string $error): void
    {
        $sql = "UPDATE {$this->name} SET status = 'refused', last_error = %s, finished_at = %s WHERE id = %s";

        $this->execute($sql, [mb_substr($error, 0, 255), self::time(), $id]);
    }

    public function postpone(string $id, string $error, int $attempts): void
    {
        $sql = "UPDATE {$this->name} SET last_error = %s, next_attempt_at = %s WHERE id = %s";

        $this->execute($sql, [mb_substr($error, 0, 255), self::time(RetrySchedule::delay($attempts)), $id]);
    }

    /** Puts a refused, waiting or spam submission at the head of the queue. */
    public function requeue(string $id): bool
    {
        $sql = "UPDATE {$this->name} SET status = 'pending', next_attempt_at = %s, finished_at = NULL
            WHERE id = %s AND status <> 'delivered'";

        return $this->execute($sql, [self::time(), $id]) === 1;
    }

    /** @return int How many submissions have waited longer than this. */
    public function countWaitingLongerThan(int $seconds): int
    {
        $sql = "SELECT COUNT(*) FROM {$this->name} WHERE status = 'pending' AND created_at < %s";

        return $this->value($sql, [self::time(-$seconds)]);
    }

    /**
     * @return array<string, int> Submissions by status; every status is there.
     */
    public function countByStatus(): array
    {
        $counts = array_fill_keys(array_column(SubmissionStatus::cases(), 'value'), 0);
        $rows = $this->database->get_results("SELECT status, COUNT(*) AS number FROM {$this->name} GROUP BY status", ARRAY_A);

        foreach ($rows as $row) {
            $counts[$row['status']] = (int) $row['number'];
        }

        return $counts;
    }

    public function lastError(): string
    {
        $sql = "SELECT last_error FROM {$this->name} WHERE last_error <> '' ORDER BY next_attempt_at DESC LIMIT 1";

        return (string) $this->database->get_var($sql);
    }

    /**
     * @return list<StoredSubmission>
     */
    public function page(int $page, int $size): array
    {
        return $this->rows(
            "SELECT * FROM {$this->name} ORDER BY created_at DESC, id LIMIT %d OFFSET %d",
            [$size, ($page - 1) * $size],
        );
    }

    /**
     * @return list<StoredSubmission>
     */
    public function findByEmail(string $emailFingerprint): array
    {
        return $this->rows("SELECT * FROM {$this->name} WHERE email_fingerprint = %s", [$emailFingerprint]);
    }

    /** @return int How many times this address was put into this form lately. */
    public function countLately(string $form, string $emailFingerprint, int $seconds): int
    {
        $sql = "SELECT COUNT(*) FROM {$this->name} WHERE email_fingerprint = %s AND form = %s AND created_at > %s";

        return $this->value($sql, [$emailFingerprint, $form, self::time(-$seconds)]);
    }

    public function delete(string $id): void
    {
        $this->execute("DELETE FROM {$this->name} WHERE id = %s", [$id]);
    }

    public function deleteByEmail(string $emailFingerprint): int
    {
        return $this->execute("DELETE FROM {$this->name} WHERE email_fingerprint = %s", [$emailFingerprint]);
    }

    /** Requests that the CRM does not have yet are never deleted here. */
    public function deleteFinished(int $olderThanSeconds): int
    {
        $sql = "DELETE FROM {$this->name} WHERE status IN ('delivered', 'spam') AND created_at < %s";

        return $this->execute($sql, [self::time(-$olderThanSeconds)]);
    }

    public function drop(): void
    {
        $this->database->query("DROP TABLE IF EXISTS {$this->name}");
        delete_option(self::VERSION_OPTION);
    }

    /**
     * @param list<string|int> $values
     * @return list<StoredSubmission>
     */
    private function rows(string $sql, array $values): array
    {
        $rows = $this->database->get_results($this->database->prepare($sql, $values), ARRAY_A);

        return array_map(StoredSubmission::fromRow(...), $rows ?? []);
    }

    /**
     * @param list<string|int> $values
     */
    private function value(string $sql, array $values): int
    {
        return (int) $this->database->get_var($this->database->prepare($sql, $values));
    }

    /**
     * @param list<string|int> $values
     */
    private function execute(string $sql, array $values): int
    {
        $affected = $this->database->query((string) $this->database->prepare($sql, $values));

        if ($affected === false) {
            throw new RuntimeException('The submissions table could not be changed: ' . $this->database->last_error);
        }

        return (int) $affected;
    }

    private static function time(int $offsetSeconds = 0): string
    {
        return gmdate('Y-m-d H:i:s', time() + $offsetSeconds);
    }
}
