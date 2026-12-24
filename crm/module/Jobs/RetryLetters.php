<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Jobs;

use Espo\Core\Field\DateTime;
use Espo\Core\Job\Job\Status;
use Espo\Core\Job\JobDataLess;
use Espo\Core\Job\QueueName;
use Espo\Entities\Job;
use Espo\ORM\EntityManager;

/**
 * EspoCRM drops a letter after the second try, ten seconds after the first, and an update of the
 * mail server takes longer than that. This puts such letters back into the queue, with longer and
 * longer waits, so that they arrive as long as the server is back within a day.
 */
class RetryLetters implements JobDataLess
{
    private const DAYS = 1;
    private const BATCH_SIZE = 200;

    public function __construct(private EntityManager $entityManager) {}

    public function run(): void
    {
        $dropped = $this->entityManager
            ->getRDBRepositoryByClass(Job::class)
            ->where([
                'queue' => QueueName::E0,
                'status' => Status::FAILED,
                // EspoCRM has none left of its own.
                'attempts' => 0,
                'createdAt>' => DateTime::createNow()->addDays(-self::DAYS)->toString(),
            ])
            ->order('number')
            ->limit(0, self::BATCH_SIZE)
            ->find();

        foreach ($dropped as $letter) {
            // One is EspoCRM's own second try. At first there is no wait at all.
            $minutes = ($letter->getFailedAttempts() - 1) ** 2;
            $letter->set('failedAttempts', $letter->getFailedAttempts() + 1);
            $letter->setExecuteTime(DateTime::createNow()->addMinutes($minutes));
            $letter->setStatus(Status::PENDING);
            $this->entityManager->saveEntity($letter);
        }
    }
}
