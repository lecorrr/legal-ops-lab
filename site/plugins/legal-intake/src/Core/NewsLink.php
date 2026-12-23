<?php

declare(strict_types=1);

namespace LegalIntake\Core;

/** What the links in the letters of the news are for. */
enum NewsLink: string
{
    case Confirm = 'confirm';
    case Leave = 'leave';

    /** Offered to whoever has just left. */
    case Return = 'return';
}
