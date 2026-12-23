<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\News\Api;

use Espo\Core\Acl;
use Espo\Core\Api\Action;
use Espo\Core\Api\Request;
use Espo\Core\Api\Response;
use Espo\Core\Api\ResponseComposer;
use Espo\Core\Exceptions\BadRequest;
use Espo\Core\Exceptions\Forbidden;
use Espo\Modules\Legal\Entities\TelegramReader;
use Espo\Modules\Legal\Tools\News\TelegramNews;

/** Somebody said yes to the news in Telegram. */
class PostTelegramReader implements Action
{
    public function __construct(private TelegramNews $news, private Acl $acl) {}

    public function process(Request $request): Response
    {
        if (!$this->acl->checkScope(TelegramReader::ENTITY_TYPE, 'create')) {
            throw new Forbidden();
        }

        $data = $request->getParsedBody();
        $chat = (string) ($data->chat ?? '');

        if (preg_match('/^\d{1,20}$/', $chat) !== 1) {
            throw new BadRequest('The number of a chat with one person is needed.');
        }

        $this->news->join($chat, (string) ($data->name ?? ''));

        return ResponseComposer::json(true);
    }
}
