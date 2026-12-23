<?php

declare(strict_types=1);

namespace LegalOpsLab\Tests\Intake;

use DateTimeImmutable;
use LegalIntake\Core\Form;
use LegalIntake\Core\Origin;
use LegalIntake\Core\Submission;
use PHPUnit\Framework\TestCase;

final class SubmissionTest extends TestCase
{
    public function testBecomesAnInquiryOfTheCrm(): void
    {
        $submission = $this->submission(
            values: ['name' => 'Олена', 'email' => 'olena@example.com', 'practice' => 'other', 'message' => 'Текст', 'consent' => 'yes'],
            origin: new Origin('https://www.fictio.test/contacts/', utmSource: 'google'),
        );

        self::assertSame([
            'externalId' => 'some-id',
            'channel' => 'Website',
            'form' => 'request',
            'language' => 'uk',
            'name' => 'Олена',
            'email' => 'olena@example.com',
            'practiceAreaCode' => 'other',
            'message' => 'Текст',
            'page' => 'https://www.fictio.test/contacts/',
            'utmSource' => 'google',
            'consentVersion' => 'uk-12345678',
            'consentAt' => '2026-12-22 08:30:00',
            'submittedAt' => '2026-12-22 08:30:00',
        ], $submission->toCrm('some-id'));
    }

    public function testAReaderOfTheNewsIsAnAddressAndTheTextTheyAgreedTo(): void
    {
        $submission = $this->submission(['email' => 'olena@example.com', 'consent' => 'yes'], form: Form::News);

        self::assertSame(
            ['emailAddress' => 'olena@example.com', 'newsConsent' => 'uk-12345678'],
            $submission->toCrm('some-id'),
        );
    }

    public function testTheFingerprintDependsOnTheTextAndNotOnTheTime(): void
    {
        $first = $this->submission(['message' => 'A'], time: '2026-12-22 10:30:00');
        $sameLater = $this->submission(['message' => 'A'], time: '2026-12-22 10:31:00');
        $other = $this->submission(['message' => 'B'], time: '2026-12-22 10:30:00');

        self::assertSame($first->fingerprint(), $sameLater->fingerprint());
        self::assertNotSame($first->fingerprint(), $other->fingerprint());
    }

    /** @dataProvider origins */
    public function testKeepsOnlyWhatIsNeededOfTheOrigin(array $input, Origin $expected): void
    {
        self::assertEquals($expected, Origin::fromInput($input));
    }

    public function origins(): iterable
    {
        yield 'the query is cut off' => [
            ['page' => 'https://www.fictio.test/?token=1#a', 'referrer' => 'https://search.example/?q=private+words'],
            new Origin('https://www.fictio.test/', 'https://search.example/'),
        ];
        yield 'not an address' => [
            ['page' => 'javascript:alert(1)', 'referrer' => ['x']],
            new Origin(''),
        ];
        yield 'tags lose markup' => [
            ['page' => '', 'utm_source' => '<b>google</b>', 'utm_campaign' => str_repeat('a', 200)],
            new Origin('', utmSource: 'bgoogleb', utmCampaign: str_repeat('a', 100)),
        ];
    }

    private function submission(
        array $values,
        ?Origin $origin = null,
        string $time = '2026-12-22 10:30:00',
        Form $form = Form::Request,
    ): Submission {
        return new Submission(
            form: $form,
            language: 'uk',
            values: $values,
            origin: $origin ?? new Origin(''),
            consentVersion: 'uk-12345678',
            submittedAt: new DateTimeImmutable("$time Europe/Kyiv"),
        );
    }
}
