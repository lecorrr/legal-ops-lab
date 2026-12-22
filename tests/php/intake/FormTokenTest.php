<?php

declare(strict_types=1);

namespace LegalOpsLab\Tests\Intake;

use LegalIntake\Core\FormToken;
use PHPUnit\Framework\TestCase;

final class FormTokenTest extends TestCase
{
    private const NOW = 1_800_000_000;
    private const KEY = 'key';

    public function testKnowsWhenTheFormWasOpened(): void
    {
        $token = FormToken::parse(FormToken::issue(self::NOW, self::KEY), self::KEY);

        self::assertTrue($token->isTooFresh(self::NOW + 1));
        self::assertFalse($token->isTooFresh(self::NOW + 2));
        self::assertFalse($token->isExpired(self::NOW + 7 * 86400));
        self::assertTrue($token->isExpired(self::NOW + 7 * 86400 + 1));
    }

    public function testOneFormGivesOneIdAndAnotherFormAnother(): void
    {
        $first = FormToken::issue(self::NOW, self::KEY);
        $second = FormToken::issue(self::NOW, self::KEY);
        $id = FormToken::parse($first, self::KEY)->submissionId();

        self::assertSame($id, FormToken::parse($first, self::KEY)->submissionId());
        self::assertNotSame($id, FormToken::parse($second, self::KEY)->submissionId());
        self::assertMatchesRegularExpression('/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/', $id);
    }

    public function testRefusesATokenThatWasNotMadeHere(): void
    {
        $token = FormToken::issue(self::NOW, self::KEY);
        [$nonce, , $signature] = explode('.', $token);

        self::assertNull(FormToken::parse($token, 'another key'));
        self::assertNull(FormToken::parse("$nonce." . (self::NOW - 60) . ".$signature", self::KEY));
        self::assertNull(FormToken::parse('', self::KEY));
        self::assertNull(FormToken::parse('a.b.c', self::KEY));
    }
}
