<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Setup;

use Espo\Core\Utils\ApiKey;
use Espo\Core\Utils\Config;
use Espo\Core\Utils\Config\ConfigWriter;
use Espo\Core\Utils\Crypt;
use Espo\Entities\Role;
use Espo\Entities\User;
use Espo\Modules\Legal\Classes\Authentication\WebsiteOnlySends;
use Espo\ORM\EntityManager;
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
        private EntityManager $entityManager,
        private Config $config,
        private ConfigWriter $configWriter,
        private ApiKey $apiKey,
        private Crypt $crypt,
    ) {}

    /**
     * @return Generator<string> What was changed, one line each.
     */
    public function run(): Generator
    {
        yield from $this->settings();
        yield from $this->mailAccount();
        yield from $this->calendar();
        yield from $this->practiceAreas();
        yield from $this->roles();
        yield from $this->websiteUser();
    }

    /**
     * @return Generator<string>
     */
    private function settings(): Generator
    {
        // Mails link to this address, which changes when the lab moves to another port.
        $settings = [...Resource::json('settings'), 'siteUrl' => Resource::variable('ESPOCRM_SITE_URL')];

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

        [$account, $isChanged] = $this->records->ensure('InboundEmail', ['emailAddress' => $address], [
            'name' => $this->config->get('outboundEmailFromName'),
            'status' => 'Active',
            'useImap' => false,
            'useSmtp' => true,
            'smtpHost' => Resource::variable('LEGAL_SMTP_HOST'),
            'smtpPort' => (int) Resource::variable('LEGAL_SMTP_PORT'),
            'smtpAuth' => true,
            'smtpUsername' => $address,
            'smtpSecurity' => 'SSL',
        ]);

        // The CRM stores passwords encrypted, and the same one looks different every time.
        $password = Resource::secret('LEGAL_SMTP_PASSWORD_FILE');
        $stored = $account->get('smtpPassword');

        if (!$stored || $this->crypt->decrypt($stored) !== $password) {
            $account->set('smtpPassword', $this->crypt->encrypt($password));
            $this->entityManager->saveEntity($account);
            $isChanged = true;
        }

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
     * The website signs its requests with a key of its own, which WebsiteOnlySends limits to
     * adding inquiries. Whoever takes over the website can therefore read nothing in the CRM.
     *
     * @return Generator<string>
     */
    private function websiteUser(): Generator
    {
        [$user, $isChanged] = $this->records->ensure(User::ENTITY_TYPE, ['userName' => WebsiteOnlySends::USER_NAME], [
            'type' => User::TYPE_API,
            'authMethod' => 'Hmac',
            'apiKey' => Resource::secret('LEGAL_WEBSITE_API_KEY_FILE'),
            'isActive' => true,
        ]);

        $secret = Resource::secret('LEGAL_WEBSITE_API_SECRET_FILE');

        if ($this->apiKey->getSecretKeyForUserId($user->getId()) !== $secret) {
            $this->apiKey->storeSecretKeyForUserId($user->getId(), $secret);
            $isChanged = true;
        }

        $role = $this->entityManager
            ->getRDBRepositoryByClass(Role::class)
            ->where(['name' => 'Website'])
            ->findOne();
        $roles = $this->entityManager->getRelation($user, 'roles');

        if ($role !== null && !$roles->isRelated($role)) {
            $roles->relate($role);
            $isChanged = true;
        }

        if ($isChanged) {
            yield 'API user for the website';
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
