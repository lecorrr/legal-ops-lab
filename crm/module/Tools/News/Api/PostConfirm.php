<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\News\Api;

use Espo\Core\Api\Action;
use Espo\Core\Api\Request;
use Espo\Core\Api\Response;
use Espo\Core\Api\ResponseComposer;
use Espo\Tools\LeadCapture\CaptureService;
use Espo\Tools\LeadCapture\ConfirmResult;

/**
 * Confirms a subscription. EspoCRM's own link does it as soon as anybody opens it, and mail
 * filters open the links in a letter before its reader does. This one is behind a button on the
 * website. "410 Gone" says that the link has run out.
 */
class PostConfirm implements Action
{
    public function __construct(private CaptureService $service) {}

    public function process(Request $request): Response
    {
        $result = $this->service->confirmOptIn((string) $request->getRouteParam('id'));

        return $result->getStatus() === ConfirmResult::STATUS_SUCCESS
            ? ResponseComposer::json(true)
            : ResponseComposer::empty()->setStatus(410);
    }
}
