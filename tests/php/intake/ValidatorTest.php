<?php

declare(strict_types=1);

namespace LegalOpsLab\Tests\Intake;

use LegalIntake\Core\Form;
use LegalIntake\Core\Problem;
use LegalIntake\Core\Validator;
use PHPUnit\Framework\TestCase;

final class ValidatorTest extends TestCase
{
    private const REQUEST = [
        'name' => 'Олена Коваленко',
        'email' => 'olena@example.com',
        'practice' => 'it-contracts',
        'message' => "Перший рядок\nдругий рядок",
        'consent' => 'yes',
    ];

    public function testACompleteRequestPasses(): void
    {
        $result = Validator::check(Form::Request, self::REQUEST);

        self::assertSame([], $result->problems);
        self::assertSame(self::REQUEST, $result->values);
    }

    /** @dataProvider mistakes */
    public function testNamesTheProblemOfAField(string $field, mixed $value, Problem $problem): void
    {
        $result = Validator::check(Form::Request, [...self::REQUEST, $field => $value]);

        self::assertSame([$field => $problem], $result->problems);
    }

    public function mistakes(): iterable
    {
        yield 'no name' => ['name', '', Problem::Missing];
        yield 'a name of spaces' => ['name', " \u{00A0}\t", Problem::Missing];
        yield 'a list for a name' => ['name', ['a', 'b'], Problem::Missing];
        yield 'broken encoding' => ['name', "\xC3\x28", Problem::Missing];
        yield 'a name that does not fit the CRM' => ['name', str_repeat('я', 151), Problem::TooLong];
        yield 'an address without a domain' => ['email', 'olena@', Problem::BadEmail];
        yield 'two addresses' => ['email', 'a@example.com, b@example.com', Problem::BadEmail];
        yield 'an unknown practice' => ['practice', 'divorce', Problem::NotAChoice];
        yield 'words for a phone' => ['phone', 'later', Problem::BadPhone];
        yield 'no consent' => ['consent', '', Problem::NoConsent];
        yield 'a consent we did not offer' => ['consent', 'maybe', Problem::NoConsent];
    }

    public function testReportsAllProblemsAtOnce(): void
    {
        $result = Validator::check(Form::Request, []);

        self::assertSame(['name', 'email', 'practice', 'message', 'consent'], array_keys($result->problems));
    }

    public function testLeavesOutEmptyOptionalFields(): void
    {
        $result = Validator::check(Form::Request, [...self::REQUEST, 'company' => ' ', 'phone' => '']);

        self::assertSame(self::REQUEST, $result->values);
    }

    public function testIgnoresFieldsTheFormDoesNotHave(): void
    {
        $result = Validator::check(Form::Request, [...self::REQUEST, 'assignedUserId' => '1', 'status' => 'Answered']);

        self::assertSame(self::REQUEST, $result->values);
    }

    public function testRemovesInvisibleCharactersButKeepsTheLinesOfAMessage(): void
    {
        $result = Validator::check(Form::Request, [
            ...self::REQUEST,
            'name' => "Олена\u{202E} Коваленко\0",
            'message' => "Один\r\nдва\u{0007}",
        ]);

        self::assertSame('Олена Коваленко', $result->values['name']);
        self::assertSame("Один\nдва", $result->values['message']);
    }

    public function testAskingForACallNeedsAPhoneAndNoEmail(): void
    {
        $input = ['name' => 'Олена', 'phone' => '0671234567', 'call_time' => 'morning', 'consent' => 'yes'];

        self::assertSame([], Validator::check(Form::Callback, $input)->problems);
        self::assertSame(
            ['phone' => Problem::Missing],
            Validator::check(Form::Callback, [...$input, 'phone' => ''])->problems,
        );
    }
}
