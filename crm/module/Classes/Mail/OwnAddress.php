<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Classes\Mail;

use Espo\Core\Mail\Smtp\Handler;
use Espo\Core\Mail\SmtpParams;

/**
 * Letters leave with the address of the account that sends them. EspoCRM writes the CRM's own
 * address into the letter that asks to confirm a subscription, whichever account it goes through,
 * and the mail server lets nobody write from an address that is not theirs.
 */
class OwnAddress implements Handler
{
    public function handle(SmtpParams $params, ?string $id): SmtpParams
    {
        return $params->withFromAddress($params->getUsername());
    }
}
