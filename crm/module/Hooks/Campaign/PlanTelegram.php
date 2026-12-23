<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Hooks\Campaign;

use Espo\Core\Hook\Hook\BeforeSave;
use Espo\Modules\Crm\Entities\Campaign;
use Espo\Modules\Legal\Tools\News\TelegramIssue;
use Espo\ORM\Entity;
use Espo\ORM\Repository\Option\SaveOptions;

/**
 * An issue with a text and a time is planned. Once it goes out, its text is what people have read.
 *
 * @implements BeforeSave<Campaign>
 */
class PlanTelegram implements BeforeSave
{
    public function beforeSave(Entity $entity, SaveOptions $options): void
    {
        $status = $entity->get('telegramStatus');

        if (in_array($status, [TelegramIssue::STATUS_SENDING, TelegramIssue::STATUS_SENT], true)) {
            $entity->set('telegramText', $entity->getFetched('telegramText'));
            $entity->set('telegramSendAt', $entity->getFetched('telegramSendAt'));

            return;
        }

        $isPlanned = trim((string) $entity->get('telegramText')) !== '' && $entity->get('telegramSendAt');
        $entity->set('telegramStatus', $isPlanned ? TelegramIssue::STATUS_PLANNED : TelegramIssue::STATUS_NONE);
    }
}
