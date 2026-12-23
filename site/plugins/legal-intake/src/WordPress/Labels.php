<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\Field;
use LegalIntake\Core\Form;
use LegalIntake\Core\NewsLink;

final class Labels
{
    /** What an entry of the queue is: a form, or a link from a letter. */
    public static function entry(string $kind): string
    {
        return match ($kind) {
            Form::Request->value => __('Request', 'legal-intake'),
            Form::Callback->value => __('Call back', 'legal-intake'),
            Form::News->value => __('News: wants to subscribe', 'legal-intake'),
            NewsLink::Confirm->value => __('News: confirmed the address', 'legal-intake'),
            NewsLink::Leave->value => __('News: unsubscribed', 'legal-intake'),
            NewsLink::Return->value => __('News: came back', 'legal-intake'),
            default => $kind,
        };
    }

    public static function button(Form $form): string
    {
        return match ($form) {
            Form::Request => __('Send the request', 'legal-intake'),
            Form::Callback => __('Call me back', 'legal-intake'),
            Form::News => __('Subscribe', 'legal-intake'),
        };
    }

    public static function newsLink(NewsLink $link): string
    {
        return match ($link) {
            NewsLink::Confirm => __('Confirm the subscription', 'legal-intake'),
            NewsLink::Leave => __('Unsubscribe', 'legal-intake'),
            NewsLink::Return => __('Subscribe again', 'legal-intake'),
        };
    }

    public static function field(Field $field): string
    {
        return match ($field->name) {
            'name' => __('Your name', 'legal-intake'),
            'email' => __('Email', 'legal-intake'),
            'phone' => __('Phone', 'legal-intake'),
            'company' => __('Company', 'legal-intake'),
            'practice' => __('What is it about', 'legal-intake'),
            'other_side' => __('The other side', 'legal-intake'),
            'message' => __('What happened or what you need', 'legal-intake'),
            'call_time' => __('When to call', 'legal-intake'),
            default => $field->name,
        };
    }

    public static function hint(Field $field): string
    {
        return match ($field->name) {
            'other_side' => __('The company or person you have a dispute or a contract with. We check that we do not already work for them.', 'legal-intake'),
            'message' => __('A few sentences are enough. Do not send documents or confidential details yet: first we check for a conflict of interest.', 'legal-intake'),
            default => '',
        };
    }

    public static function choice(string $choice): string
    {
        return match ($choice) {
            'trademarks' => __('Trademarks and copyright', 'legal-intake'),
            'it-contracts' => __('IT contracts', 'legal-intake'),
            'personal-data' => __('Personal data and GDPR', 'legal-intake'),
            'companies-abroad' => __('Companies abroad', 'legal-intake'),
            'other' => __('Something else', 'legal-intake'),
            'any' => __('Any time', 'legal-intake'),
            'morning' => __('9:00 to 12:00', 'legal-intake'),
            'afternoon' => __('12:00 to 15:00', 'legal-intake'),
            'evening' => __('15:00 to 18:00', 'legal-intake'),
            default => $choice,
        };
    }
}
