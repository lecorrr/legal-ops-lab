<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Jobs;

use Espo\Core\Field\DateTime;
use Espo\Core\Job\JobDataLess;
use Espo\Entities\WebhookQueueItem;
use Espo\ORM\EntityManager;

/**
 * EspoCRM drops a report as soon as nobody takes the connection, and the restart of an automation
 * is enough for that. This puts such reports back into the queue, with longer and longer waits,
 * so that they arrive as long as the other side is back within six hours.
 */
class RetryHooks implements JobDataLess
{
    private const ATTEMPTS = 10;
    private const BATCH_SIZE = 200;

    public function __construct(private EntityManager $entityManager) {}

    public function run(): void
    {
        $dropped = $this->entityManager
            ->getRDBRepositoryByClass(WebhookQueueItem::class)
            ->where(['status' => WebhookQueueItem::STATUS_FAILED, 'attempts<' => self::ATTEMPTS])
            ->order('number')
            ->limit(0, self::BATCH_SIZE)
            ->find();

        foreach ($dropped as $report) {
            $minutes = $report->getAttempts() ** 2;
            $report->setStatus(WebhookQueueItem::STATUS_PENDING);
            $report->setProcessAt(DateTime::createNow()->addMinutes($minutes));
            $this->entityManager->saveEntity($report);
        }
    }
}
