<?php

declare(strict_types=1);

namespace LegalIntake\Core;

/** What came of one attempt to hand a request to the CRM. */
enum Outcome: string
{
    case Delivered = 'delivered';

    /** The CRM is down, busy or does not accept our key: the same request may pass later. */
    case Retry = 'pending';

    /** The CRM read the request and does not take it. Sending it again changes nothing. */
    case Refused = 'refused';

    /** A link from a letter that has run out, about which nobody can do anything. */
    case Gone = 'gone';

    public static function fromHttpStatus(int $status): self
    {
        return match (true) {
            $status >= 200 && $status < 300 => self::Delivered,
            // The CRM already has a request with this id: an earlier answer got lost.
            $status === 409 => self::Delivered,
            in_array($status, [401, 403, 404, 408, 425, 429], true) => self::Retry,
            $status >= 400 && $status < 500 => self::Refused,
            default => self::Retry,
        };
    }
}
