<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\Form;

/** The text a visitor agrees to, and a mark that tells later which text it was. */
final class Consent
{
    public static function text(Form $form): string
    {
        return $form === Form::News
            ? __('I want to get your news at this address. I can leave at any time.', 'legal-intake')
            : __('I agree to the processing of my data so that you can answer this request.', 'legal-intake');
    }

    /** Changes with the text, so the CRM record leads to the exact wording in the repository. */
    public static function version(Form $form, string $language): string
    {
        return $language . '-' . substr(hash('sha256', self::text($form)), 0, 8);
    }
}
