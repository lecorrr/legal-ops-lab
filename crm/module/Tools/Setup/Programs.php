<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Setup;

use Espo\Core\Utils\ApiKey;
use Espo\Entities\Role;
use Espo\Entities\User;
use Espo\Modules\Legal\Classes\Authentication\ProgramsDoTheirWork;
use Espo\Modules\Legal\Tools\Automation\Hooks;
use Espo\ORM\Entity;
use Espo\ORM\EntityManager;
use Generator;

/**
 * The accounts of programs. Each has a key of its own, a role, and a list of what the key may be
 * used for in ProgramsDoTheirWork.
 */
class Programs
{
    public function __construct(
        private Records $records,
        private EntityManager $entityManager,
        private ApiKey $apiKey,
        private Hooks $hooks,
    ) {}

    /**
     * @return Generator<string> What was changed, one line each.
     */
    public function run(): Generator
    {
        if ($this->website()) {
            yield 'API user for the website';
        }

        if ($this->withKey(ProgramsDoTheirWork::AUTOMATION, 'Automation', 'LEGAL_AUTOMATION_API_KEY_FILE')) {
            yield 'API user for the automation';
        }

        if ($this->withKey(ProgramsDoTheirWork::ASSISTANT, 'Assistant', 'LEGAL_ASSISTANT_API_KEY_FILE')) {
            yield 'API user for the assistant';
        }

        if ($this->hooks->ensure(Resource::variable('LEGAL_HOOK_URL'), Resource::secret('LEGAL_HOOK_KEY_FILE'))) {
            yield 'webhook for the automation';
        }
    }

    /** The website signs every request, so that its secret never travels. */
    private function website(): bool
    {
        [$user, $isChanged] = $this->user(ProgramsDoTheirWork::WEBSITE, 'Website', [
            'authMethod' => 'Hmac',
            'apiKey' => Resource::secret('LEGAL_WEBSITE_API_KEY_FILE'),
        ]);
        $secret = Resource::secret('LEGAL_WEBSITE_API_SECRET_FILE');

        if ($this->apiKey->getSecretKeyForUserId($user->getId()) === $secret) {
            return $isChanged;
        }

        $this->apiKey->storeSecretKeyForUserId($user->getId(), $secret);

        return true;
    }

    private function withKey(string $name, string $role, string $keyVariable): bool
    {
        [, $isChanged] = $this->user($name, $role, [
            'authMethod' => 'ApiKey',
            'apiKey' => Resource::secret($keyVariable),
        ]);

        return $isChanged;
    }

    /**
     * @param array<string, string> $values
     * @return array{Entity, bool} The user and whether anything was written.
     */
    private function user(string $name, string $roleName, array $values): array
    {
        [$user, $isChanged] = $this->records->ensure(User::ENTITY_TYPE, ['userName' => $name], [
            'type' => User::TYPE_API,
            'isActive' => true,
            ...$values,
        ]);
        $role = $this->entityManager
            ->getRDBRepositoryByClass(Role::class)
            ->where(['name' => $roleName])
            ->findOne();
        $roles = $this->entityManager->getRelation($user, 'roles');

        if ($role === null || $roles->isRelated($role)) {
            return [$user, $isChanged];
        }

        $roles->relate($role);

        return [$user, true];
    }
}
