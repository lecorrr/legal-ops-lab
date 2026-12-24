<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Setup;

use Espo\Core\Acl\Cache\Clearer;
use Espo\Core\Utils\Config;
use Espo\Core\Utils\Config\ConfigWriter;
use Espo\Entities\Role;
use Generator;
use stdClass;

/**
 * Brings a CRM to the state the repository describes. It can run on every start: a second run
 * changes nothing. Roles and settings follow the repository; practice areas and working hours
 * are only created, because the firm edits them in the CRM.
 */
class Setup
{
    public function __construct(
        private Records $records,
        private Config $config,
        private ConfigWriter $configWriter,
        private Administrator $administrator,
        private MailAccounts $mailAccounts,
        private Programs $programs,
        private News $news,
        private Knowledge $knowledge,
        private Clearer $rememberedRights,
    ) {}

    /**
     * @return Generator<string> What was changed, one line each.
     */
    public function run(): Generator
    {
        yield from $this->settings();
        yield from $this->administrator->run();
        yield from $this->mailAccount();
        yield from $this->calendar();
        yield from $this->practiceAreas();
        yield from $this->roles();
        yield from $this->programs->run();
        // The CRM is running, and it remembers what everybody may do.
        $this->rememberedRights->clearForAllInternalUsers();
        yield from $this->news->run();
        yield from $this->knowledge->run();
    }

    /**
     * @return Generator<string>
     */
    private function settings(): Generator
    {
        // Mails link to these addresses, which change when the lab moves to another port. Readers of the
        // news are led to the website and never see the CRM.
        $settings = [
            ...Resource::json('settings'),
            'siteUrl' => Resource::address('ESPOCRM_SITE_URL'),
            'leadCaptureSiteUrl' => Resource::address('LEGAL_WEBSITE_URL'),
            'massEmailSiteUrl' => Resource::address('LEGAL_WEBSITE_URL'),
            'webhookAllowedAddressList' => [parse_url(Resource::variable('LEGAL_HOOK_URL'), PHP_URL_HOST)
                . ':' . parse_url(Resource::variable('LEGAL_HOOK_URL'), PHP_URL_PORT)],
        ];

        foreach ($settings as $name => $value) {
            if (json_encode($this->config->get($name)) === json_encode($value)) {
                continue;
            }

            $this->configWriter->set($name, json_decode((string) json_encode($value)));

            yield "setting $name";
        }

        $this->configWriter->save();
    }

    /**
     * The system sends its mail through the group account whose address is set as the sender.
     *
     * @return Generator<string>
     */
    private function mailAccount(): Generator
    {
        $address = $this->config->get('outboundEmailFromAddress');
        $name = $this->config->get('outboundEmailFromName');
        [, $isChanged] = $this->mailAccounts->ensure($address, $name, 'LEGAL_SMTP_PASSWORD_FILE');

        if ($isChanged) {
            yield "mail account $address";
        }
    }

    /**
     * @return Generator<string>
     */
    private function calendar(): Generator
    {
        if ($this->config->get('workingTimeCalendarId')) {
            return;
        }

        $data = Resource::json('calendar');
        [$calendar] = $this->records->createMissing('WorkingTimeCalendar', ['name' => $data['name']], $data);

        $this->configWriter->set('workingTimeCalendarId', $calendar->getId());
        $this->configWriter->set('workingTimeCalendarName', $data['name']);
        $this->configWriter->save();

        yield 'working hours';
    }

    /**
     * @return Generator<string>
     */
    private function practiceAreas(): Generator
    {
        foreach (Resource::json('practice-areas') as $data) {
            [, $isCreated] = $this->records->createMissing('PracticeArea', ['code' => $data['code']], $data);

            if ($isCreated) {
                yield "practice area {$data['code']}";
            }
        }
    }

    /**
     * @return Generator<string>
     */
    private function roles(): Generator
    {
        foreach (Resource::json('roles') as $role) {
            $role['data'] = self::asObject($role['data']);
            $role['fieldData'] = self::asObject($role['fieldData'] ?? []);
            [, $isChanged] = $this->records->ensure(Role::ENTITY_TYPE, ['name' => $role['name']], $role);

            if ($isChanged) {
                yield "role {$role['name']}";
            }
        }
    }

    /**
     * EspoCRM keeps nested data as objects all the way down and compares it that way.
     *
     * @param array<string, mixed> $value
     */
    private static function asObject(array $value): stdClass
    {
        return json_decode((string) json_encode((object) $value));
    }
}
