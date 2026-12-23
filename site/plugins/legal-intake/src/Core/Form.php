<?php

declare(strict_types=1);

namespace LegalIntake\Core;

/**
 * The forms of the site. The length limits are those of the matching fields in the CRM, so
 * what passes here is not refused there.
 */
enum Form: string
{
    case Request = 'request';
    case Callback = 'callback';
    case News = 'news';

    /** The codes of the practice areas in the CRM. */
    public const PRACTICES = ['trademarks', 'it-contracts', 'personal-data', 'companies-abroad', 'other'];

    public const CALL_TIMES = ['any', 'morning', 'afternoon', 'evening'];

    /**
     * @return list<Field>
     */
    public function fields(): array
    {
        return match ($this) {
            self::Request => [
                new Field('name', FieldType::Text, isRequired: true, maxLength: 150),
                new Field('email', FieldType::Email, isRequired: true, maxLength: 254),
                new Field('phone', FieldType::Phone, maxLength: 40),
                new Field('company', FieldType::Text),
                new Field('practice', FieldType::Choice, isRequired: true, choices: self::PRACTICES),
                new Field('other_side', FieldType::Text),
                new Field('message', FieldType::LongText, isRequired: true, maxLength: 5000),
                new Field('consent', FieldType::Consent, isRequired: true),
            ],
            self::Callback => [
                new Field('name', FieldType::Text, isRequired: true, maxLength: 150),
                new Field('phone', FieldType::Phone, isRequired: true, maxLength: 40),
                new Field('call_time', FieldType::Choice, isRequired: true, choices: self::CALL_TIMES),
                new Field('consent', FieldType::Consent, isRequired: true),
            ],
            self::News => [
                new Field('email', FieldType::Email, isRequired: true, maxLength: 254),
                new Field('consent', FieldType::Consent, isRequired: true),
            ],
        };
    }
}
