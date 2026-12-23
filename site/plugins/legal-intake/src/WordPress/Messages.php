<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\Form;
use LegalIntake\Core\NewsLink;
use LegalIntake\Core\Outcome;
use LegalIntake\Core\Problem;

final class Messages
{
    public static function accepted(Form $form): string
    {
        return $form === Form::News
            ? __('Almost done. We have sent you a letter: press the button in it to confirm the address. If it does not come, look into the spam folder. You may also be subscribed already.', 'legal-intake')
            : __('We have your request. A lawyer will answer within one working day.', 'legal-intake');
    }

    /** @param ?Outcome $result Null before the button on the page was pressed. */
    public static function news(NewsLink $link, ?Outcome $result): string
    {
        return match ($result) {
            null => match ($link) {
                NewsLink::Confirm => __('One more step: confirm that you want to get our news at this address.', 'legal-intake'),
                default => __('You no longer want to get our news?', 'legal-intake'),
            },
            Outcome::Delivered => match ($link) {
                NewsLink::Confirm => __('Done, you are subscribed. The first letter comes with the next issue.', 'legal-intake'),
                NewsLink::Leave => __('You are unsubscribed. No more news will come to this address.', 'legal-intake'),
                NewsLink::Return => __('Your subscription is back. The next issue will come as before.', 'legal-intake'),
            },
            Outcome::Gone => $link === NewsLink::Confirm
                ? __('This link no longer works. Subscribe once more, and a new letter will come.', 'legal-intake')
                : __('This link no longer works. Answer any of our letters, and we will take the address off the list ourselves.', 'legal-intake'),
            default => __('We have it. A part of our system does not answer right now, so it takes effect a little later. There is nothing more for you to do.', 'legal-intake'),
        };
    }

    public static function noConnection(): string
    {
        return __('The form was not sent: there is no connection to the site. What you typed is still here, press the button once more in a minute.', 'legal-intake');
    }

    public static function failure(SubmitResult $result): string
    {
        return match ($result->error) {
            '' => __('The form was not sent. Correct the marked fields and send it again.', 'legal-intake'),
            SubmitResult::TOO_MANY => __('Too many forms came from your network. Try again in ten minutes or call us.', 'legal-intake'),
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
            Problem::NoConsent => __('We may not do this without your consent.', 'legal-intake'),
        };
    }
}
