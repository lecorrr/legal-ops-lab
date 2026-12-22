<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\Problem;

final class Messages
{
    public static function accepted(): string
    {
        return __('We have your request. A lawyer will answer within one working day.', 'legal-intake');
    }

    public static function noConnection(): string
    {
        return __('The request was not sent: there is no connection to the site. Your text is still here, press the button once more in a minute.', 'legal-intake');
    }

    public static function failure(SubmitResult $result): string
    {
        return match ($result->error) {
            '' => __('The request was not sent. Correct the marked fields and send it again.', 'legal-intake'),
            SubmitResult::TOO_MANY => __('There were too many requests from your network. Try again in ten minutes or call us.', 'legal-intake'),
            SubmitResult::TOO_FAST => __('The form was sent too quickly. Press the button once more.', 'legal-intake'),
            default => __('The page was open for a long time. Nothing is lost: press the button once more.', 'legal-intake'),
        };
    }

    public static function problem(Problem $problem): string
    {
        return match ($problem) {
            Problem::Missing => __('Fill in this field.', 'legal-intake'),
            Problem::TooLong => __('This text is too long. Shorten it.', 'legal-intake'),
            Problem::BadEmail => __('Check the address: it should look like name@example.com.', 'legal-intake'),
            Problem::BadPhone => __('Check the number: it should look like 067 123 45 67 or +48 22 123 45 67.', 'legal-intake'),
            Problem::NotAChoice => __('Choose one of the options.', 'legal-intake'),
            Problem::NoConsent => __('We cannot answer without your consent.', 'legal-intake'),
        };
    }
}
