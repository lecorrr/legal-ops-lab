<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\Vault;

/** Joins WordPress's own tools for personal data requests (Tools, Export and Erase Personal Data). */
final readonly class PersonalData
{
    public const KEEP_DAYS = 30;

    public function __construct(
        private SubmissionTable $table,
        private Vault $vault,
    ) {}

    public function register(): void
    {
        $name = __('Requests to the firm', 'legal-intake');

        add_filter('wp_privacy_personal_data_exporters', fn(array $exporters): array => [
            ...$exporters,
            'legal-intake' => ['exporter_friendly_name' => $name, 'callback' => $this->export(...)],
        ]);
        add_filter('wp_privacy_personal_data_erasers', fn(array $erasers): array => [
            ...$erasers,
            'legal-intake' => ['eraser_friendly_name' => $name, 'callback' => $this->erase(...)],
        ]);
    }

    public function deleteOld(): int
    {
        return $this->table->deleteFinished(self::KEEP_DAYS * DAY_IN_SECONDS);
    }

    /**
     * @return array{data: list<array<string, mixed>>, done: bool}
     */
    private function export(string $email): array
    {
        $data = [];

        foreach ($this->table->findByEmail($this->vault->fingerprint($email)) as $submission) {
            $values = [];

            foreach ($this->vault->unlock($submission->payload) as $name => $value) {
                $values[] = ['name' => $name, 'value' => $value];
            }

            $data[] = [
                'group_id' => 'legal-intake',
                'group_label' => __('Requests to the firm', 'legal-intake'),
                'item_id' => "legal-intake-{$submission->id}",
                'data' => $values,
            ];
        }

        return ['data' => $data, 'done' => true];
    }

    /**
     * @return array{items_removed: int, items_retained: bool, messages: list<string>, done: bool}
     */
    private function erase(string $email): array
    {
        return [
            'items_removed' => $this->table->deleteByEmail($this->vault->fingerprint($email)),
            'items_retained' => false,
            'messages' => [__('The CRM keeps its own record. Erase it there too.', 'legal-intake')],
            'done' => true,
        ];
    }
}
