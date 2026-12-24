<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Setup;

use Espo\Core\Utils\PasswordHash;
use Espo\Entities\User;
use Espo\ORM\EntityManager;
use Generator;
use RuntimeException;

/**
 * The account that nobody has for everyday work. EspoCRM reads its password only once, when it is
 * installed, and a new one in secrets/ would open nothing.
 */
class Administrator
{
    public function __construct(
        private EntityManager $entityManager,
        private PasswordHash $passwordHash,
    ) {}

    /**
     * @return Generator<string> What was changed, one line each.
     */
    public function run(): Generator
    {
        $name = Resource::variable('ESPOCRM_ADMIN_USERNAME');
        // The start script of the image has read it from the file.
        $password = Resource::variable('ESPOCRM_ADMIN_PASSWORD');
        $user = $this->entityManager
            ->getRDBRepositoryByClass(User::class)
            ->where(['userName' => $name])
            ->findOne()
            ?? throw new RuntimeException("The CRM has no user '$name'.");

        if ($this->passwordHash->verify($password, $user->getPassword())) {
            return;
        }

        // This also ends the sessions that were opened with the old one.
        $user->set(User::FIELD_PASSWORD, $this->passwordHash->hash($password));
        $this->entityManager->saveEntity($user);

        yield "password of $name";
    }
}
