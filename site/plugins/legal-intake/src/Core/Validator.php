<?php

declare(strict_types=1);

namespace LegalIntake\Core;

final readonly class Validator
{
    /**
     * @param array<string, string> $values Checked values of the fields that were filled in.
     * @param array<string, Problem> $problems
     */
    private function __construct(
        public array $values,
        public array $problems,
    ) {}

    /**
     * @param array<mixed> $input Whatever the browser sent. Fields the form does not have are ignored.
     */
    public static function check(Form $form, array $input): self
    {
        $values = [];
        $problems = [];

        foreach ($form->fields() as $field) {
            $text = self::text($input[$field->name] ?? '', $field->type);
            $result = $text === '' ? self::empty($field) : self::filled($field, $text);

            if ($result instanceof Problem) {
                $problems[$field->name] = $result;
            } elseif ($result !== null) {
                $values[$field->name] = $result;
            }
        }

        return new self($values, $problems);
    }

    private static function text(mixed $value, FieldType $type): string
    {
        if (!is_string($value) || !mb_check_encoding($value, 'UTF-8')) {
            return '';
        }

        $value = str_replace("\r\n", "\n", $value);
        $unwanted = $type === FieldType::LongText ? '/[^\P{C}\n\t]+/u' : '/\p{C}+/u';

        // trim() would leave the spaces that are longer than one byte.
        return (string) preg_replace([$unwanted, '/^\s+|\s+$/u'], '', $value);
    }

    private static function empty(Field $field): ?Problem
    {
        return match (true) {
            !$field->isRequired => null,
            $field->type === FieldType::Consent => Problem::NoConsent,
            default => Problem::Missing,
        };
    }

    private static function filled(Field $field, string $text): string|Problem
    {
        if (mb_strlen($text) > $field->maxLength) {
            return Problem::TooLong;
        }

        return match ($field->type) {
            FieldType::Text, FieldType::LongText => $text,
            FieldType::Email => filter_var($text, FILTER_VALIDATE_EMAIL) === false ? Problem::BadEmail : $text,
            FieldType::Phone => PhoneNumber::normalize($text) ?? Problem::BadPhone,
            FieldType::Choice => in_array($text, $field->choices, true) ? $text : Problem::NotAChoice,
            FieldType::Consent => $text === 'yes' ? $text : Problem::NoConsent,
        };
    }
}
