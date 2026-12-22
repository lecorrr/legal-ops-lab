<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Classes\Authentication;

use Espo\Core\Api\Request;
use Espo\Core\Authentication\AuthenticationData;
use Espo\Core\Authentication\Hook\OnLogin;
use Espo\Core\Authentication\Result;
use Espo\Core\Exceptions\Forbidden;

/**
 * The website's key adds inquiries and does nothing else. A role alone is not enough: EspoCRM
 * shows every user their own history, and the website's names everybody who wrote to the firm.
 */
class WebsiteOnlySends implements OnLogin
{
    public const USER_NAME = 'website';

    private const PATH = '/Inquiry';

    public function process(Result $result, AuthenticationData $data, Request $request): void
    {
        if ($result->getUser()?->getUserName() !== self::USER_NAME) {
            return;
        }

        if ($request->getMethod() === 'POST' && $request->getResourcePath() === self::PATH) {
            return;
        }

        throw new Forbidden("The website's key may only add inquiries.");
    }
}
