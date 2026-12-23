<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\News\Api;

use Espo\Core\Acl;
use Espo\Core\Api\Action;
use Espo\Core\Api\Request;
use Espo\Core\Api\Response;
use Espo\Core\Api\ResponseComposer;
use Espo\Core\Exceptions\Forbidden;
use Espo\Modules\Legal\Entities\TelegramReader;
use Espo\Modules\Legal\Tools\News\TelegramNews;

/** Somebody has had enough of the news in Telegram, or has blocked the bot. */
class DeleteTelegramReader implements Action
{
    public function __construct(private TelegramNews $news, private Acl $acl) {}

    public function process(Request $request): Response
    {
        if (!$this->acl->checkScope(TelegramReader::ENTITY_TYPE, 'edit')) {
            throw new Forbidden();
        }

        $this->news->leave(
            (string) $request->getRouteParam('chat'),
            $request->getQueryParam('blocked') !== null ? TelegramReader::STATUS_BLOCKED : TelegramReader::STATUS_LEFT,
        );

        return ResponseComposer::json(true);
    }
}
