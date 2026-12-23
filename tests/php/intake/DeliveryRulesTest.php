<?php

declare(strict_types=1);

namespace LegalOpsLab\Tests\Intake;

use LegalIntake\Core\CrmCall;
use LegalIntake\Core\CrmSignature;
use LegalIntake\Core\Outcome;
use LegalIntake\Core\RetrySchedule;
use LegalIntake\Core\Vault;
use PHPUnit\Framework\TestCase;
use RuntimeException;

final class DeliveryRulesTest extends TestCase
{
    /** @dataProvider answers */
    public function testReadsTheAnswerOfTheCrm(int $status, Outcome $expected): void
    {
        self::assertSame($expected, CrmCall::for('request', ['name' => 'Олена'], 'key')->outcome($status));
    }

    /** @dataProvider calls */
    public function testAsksTheCrmForWhatTheVisitorWanted(string $kind, string $method, string $path, array $data): void
    {
        $payload = $data === [] ? ['id' => '0123456789abcdef0'] : $data;
        $call = CrmCall::for($kind, $payload, 'the-key');

        self::assertSame([$method, $path, $data], [$call->method, $call->path, $call->data]);
        self::assertSame($path === 'Inquiry', $call->isSigned);
    }

    public function calls(): iterable
    {
        yield ['request', 'POST', 'Inquiry', ['name' => 'Олена']];
        yield ['callback', 'POST', 'Inquiry', ['phone' => '+380671234567']];
        yield ['news', 'POST', 'LeadCapture/the-key', ['emailAddress' => 'olena@example.com']];
        yield ['confirm', 'POST', 'News/confirm/0123456789abcdef0', []];
        yield ['leave', 'POST', 'Campaign/unsubscribe/0123456789abcdef0', []];
        yield ['return', 'DELETE', 'Campaign/unsubscribe/0123456789abcdef0', []];
    }

    public function testALinkThatHasRunOutIsNotAFaultOfTheCrm(): void
    {
        $link = CrmCall::for('leave', ['id' => '0123456789abcdef0'], '');

        self::assertSame(Outcome::Gone, $link->outcome(404));
        self::assertSame(Outcome::Gone, $link->outcome(410));
        self::assertSame(Outcome::Delivered, $link->outcome(200));
        self::assertSame(Outcome::Retry, $link->outcome(503));
    }

    public function answers(): iterable
    {
        yield 'created' => [200, Outcome::Delivered];
        yield 'already there' => [409, Outcome::Delivered];
        yield 'a field is wrong' => [400, Outcome::Refused];
        yield 'the key is wrong' => [401, Outcome::Retry];
        yield 'the role is wrong' => [403, Outcome::Retry];
        yield 'the module is missing' => [404, Outcome::Retry];
        yield 'too many requests' => [429, Outcome::Retry];
        yield 'an error in the CRM' => [500, Outcome::Retry];
        yield 'the CRM is restarting' => [502, Outcome::Retry];
        yield 'a redirect' => [302, Outcome::Retry];
    }

    public function testWaitsLongerAfterEveryFailureButNeverMoreThanAQuarterOfAnHour(): void
    {
        self::assertSame([60, 120, 300, 900, 900], array_map(RetrySchedule::delay(...), range(1, 5)));
        self::assertSame(900, RetrySchedule::delay(100));
    }

    public function testAStoredRequestIsReadableOnlyWithTheSiteSecret(): void
    {
        $data = ['name' => 'Олена', 'message' => 'Конфіденційно'];
        $locked = (new Vault('secret'))->lock($data);

        self::assertSame($data, (new Vault('secret'))->unlock($locked));
        self::assertStringNotContainsString('Конфіденційно', (string) base64_decode($locked, true));

        $this->expectException(RuntimeException::class);
        $this->expectExceptionMessage('the site secret has changed');
        (new Vault('another secret'))->unlock($locked);
    }

    public function testADamagedRequestIsAnErrorAndNotAnEmptyRequest(): void
    {
        $this->expectException(RuntimeException::class);
        (new Vault('secret'))->unlock('');
    }

    public function testFindsAPersonWhateverTheCaseOfTheAddress(): void
    {
        $vault = new Vault('secret');

        self::assertSame($vault->fingerprint('Olena@Example.com '), $vault->fingerprint('olena@example.com'));
        self::assertNotSame($vault->fingerprint('olena@example.com'), $vault->fingerprint('olha@example.com'));
    }

    public function testSignsTheMethodAndThePathAsEspoCrmDoes(): void
    {
        $header = base64_decode(CrmSignature::header('POST', 'Inquiry', 'the-key', 'the-secret'), true);

        self::assertSame('the-key:' . hash_hmac('sha256', 'POST /Inquiry', 'the-secret'), $header);
    }
}
