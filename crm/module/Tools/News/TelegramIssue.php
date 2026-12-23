<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\News;

/** What a campaign says about its part in Telegram, in the field "telegramStatus". */
final class TelegramIssue
{
    public const STATUS_NONE = '';
    public const STATUS_PLANNED = 'Planned';
    public const STATUS_SENDING = 'Sending';
    public const STATUS_SENT = 'Sent';
}
