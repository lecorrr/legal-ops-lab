<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

enum SubmissionStatus: string
{
    case Pending = 'pending';
    case Delivered = 'delivered';
    case Refused = 'refused';
    case Spam = 'spam';
}
