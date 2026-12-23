<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Entities;

use Espo\Core\ORM\Entity;

/** Somebody who gets the news in Telegram. The bot knows a number and a first name, no more. */
class TelegramReader extends Entity
{
    public const ENTITY_TYPE = 'TelegramReader';

    public const STATUS_READING = 'Reading';
    public const STATUS_LEFT = 'Left';
    public const STATUS_BLOCKED = 'Blocked';
}
