<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use WP_CLI;

/** Requests from the site's forms on their way to the CRM. */
final readonly class Command
{
    public function __construct(
        private SubmissionTable $table,
        private Delivery $delivery,
        private PersonalData $personalData,
    ) {}

    /**
     * Sends the requests whose turn has come.
     *
     * ## OPTIONS
     *
     * [--now]
     * : Sends all that wait. For the moment after the CRM was repaired.
     *
     * @param list<string> $arguments
     * @param array{now?: bool} $options
     */
    public function deliver(array $arguments, array $options): void
    {
        if ($options['now'] ?? false) {
            $this->table->makeAllDue();
        }

        $outcomes = $this->delivery->deliverDue();

        WP_CLI::success(sprintf(
            'delivered %d, still waiting %d, refused %d',
            $outcomes['delivered'],
            $outcomes['pending'],
            $outcomes['refused'],
        ));
    }

    /**
     * Shows how many requests are in each state. Exits with 1 when requests are stuck.
     */
    public function status(): void
    {
        foreach ($this->table->countByStatus() as $status => $number) {
            WP_CLI::line(sprintf('%-10s %d', $status, $number));
        }

        $error = $this->table->lastError();

        if ($error !== '') {
            WP_CLI::line("last error: $error");
        }

        if ($this->delivery->isStuck()) {
            WP_CLI::error('Requests are not reaching the CRM.');
        }
    }

    /**
     * Sends one request again, also when the CRM refused it or it was taken for spam.
     *
     * ## OPTIONS
     *
     * <id>
     * : The id of the request.
     *
     * @param array{string} $arguments
     */
    public function retry(array $arguments): void
    {
        if (!$this->table->requeue($arguments[0])) {
            WP_CLI::error('There is no such request, or the CRM already has it.');
        }

        $this->delivery->deliverNow($arguments[0]);

        WP_CLI::line($this->table->find($arguments[0])->status->value ?? '');
    }

    /**
     * Deletes delivered requests and spam that are older than 30 days.
     */
    public function purge(): void
    {
        WP_CLI::success('deleted ' . $this->personalData->deleteOld());
    }
}
