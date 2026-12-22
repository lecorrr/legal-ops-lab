<?php

declare(strict_types=1);

namespace LegalIntake\Core;

/** What is wrong with the value of a field. */
enum Problem: string
{
    case Missing = 'missing';
    case TooLong = 'too_long';
    case BadEmail = 'bad_email';
    case BadPhone = 'bad_phone';
    case NotAChoice = 'not_a_choice';
    case NoConsent = 'no_consent';
}
