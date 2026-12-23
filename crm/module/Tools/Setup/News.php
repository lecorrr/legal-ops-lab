<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Setup;

use Espo\Entities\EmailTemplate;
use Espo\Entities\LeadCapture;
use Espo\Entities\ScheduledJob;
use Espo\Modules\Crm\Entities\TargetList;
use Generator;

/**
 * The news by email, made of what EspoCRM has: a web form with confirmation, a list of readers and
 * a sender of its own. The letters follow the repository; the issues are written in the CRM.
 */
class News
{
    public function __construct(
        private Records $records,
        private MailAccounts $mailAccounts,
    ) {}

    /**
     * @return Generator<string> What was changed, one line each.
     */
    public function run(): Generator
    {
        $data = Resource::json('news');
        $address = Resource::variable('LEGAL_NEWS_FROM');

        [$account, $isAccountChanged] = $this->mailAccounts->ensure(
            $address,
            $data['sender'],
            'LEGAL_NEWS_PASSWORD_FILE',
            ['fromName' => $data['sender'], 'smtpIsForMassEmail' => true],
        );
        [$list, $isListNew] = $this->records->createMissing(TargetList::ENTITY_TYPE, ['name' => $data['list']]);
        [$letter, $isLetterChanged] = $this->records->ensure(
            EmailTemplate::ENTITY_TYPE,
            ['name' => $data['confirmation']['name']],
            [
                'subject' => $data['confirmation']['subject'],
                'body' => Resource::text('news/confirmation.html'),
                'isHtml' => true,
            ],
        );
        [, $isSampleNew] = $this->records->createMissing(
            EmailTemplate::ENTITY_TYPE,
            ['name' => $data['sample']['name']],
            ['subject' => $data['sample']['subject'], 'body' => self::sample('html'), 'isHtml' => true],
        );
        [, $isFormChanged] = $this->records->ensure(LeadCapture::ENTITY_TYPE, ['name' => $data['form']], [
            'isActive' => true,
            'apiKey' => Resource::secret('LEGAL_NEWS_KEY_FILE'),
            'fieldList' => ['emailAddress', 'newsConsent'],
            'duplicateCheck' => true,
            'leadSource' => 'Web Site',
            'subscribeToTargetList' => true,
            'subscribeContactToTargetList' => true,
            'targetListId' => $list->getId(),
            'optInConfirmation' => true,
            'skipOptInConfirmationIfSubscribed' => true,
            'optInConfirmationLifetime' => $data['confirmation']['hours'],
            'optInConfirmationEmailTemplateId' => $letter->getId(),
            'inboundEmailId' => $account->getId(),
        ]);
        [, $isJobChanged] = $this->records->ensure(ScheduledJob::ENTITY_TYPE, ['job' => 'ProcessMassEmail'], [
            'scheduling' => $data['rounds'],
        ]);

        if ($isAccountChanged || $isListNew || $isLetterChanged || $isSampleNew || $isFormChanged || $isJobChanged) {
            yield 'news by email';
        }
    }

    /** An issue to begin with, for the mail ("html") or for Telegram ("txt"). */
    public static function sample(string $kind): string
    {
        return str_replace('{websiteUrl}', Resource::address('LEGAL_WEBSITE_URL'), Resource::text("news/issue.$kind"));
    }
}
