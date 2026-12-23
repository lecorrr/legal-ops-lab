<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Staff;

use Espo\Classes\FieldProcessing\User\LastAccessLoader;
use Espo\Core\Acl\Cache\Clearer;
use Espo\Core\FieldProcessing\Loader\Params;
use Espo\Core\Mail\Exceptions\SendingError;
use Espo\Entities\PasswordChangeRequest;
use Espo\Entities\Role;
use Espo\Entities\User;
use Espo\Entities\UserData;
use Espo\Modules\Legal\Tools\Intake\PracticeAreas;
use Espo\ORM\Entity;
use Espo\ORM\EntityManager;
use Espo\Repositories\UserData as UserDataRepository;
use Espo\Tools\UserSecurity\Password\Service as PasswordService;
use Espo\Tools\UserSecurity\RevokeAuthenticationTokensService;
use RuntimeException;

/**
 * The accounts of the people who work here. staff/people.toml decides who has one, and the program
 * beside that list brings the CRM to it through the command legal:staff.
 */
class Accounts
{
    private const ADMIN = 'admin';
    private const API_KEY = 'API key';

    /** The second step at sign-in. People can change to an app on their phone, but not go without. */
    private const BY_MAIL = 'Email';
    private const BY_APP = 'Totp';

    public function __construct(
        private EntityManager $entityManager,
        private PasswordService $passwords,
        private RevokeAuthenticationTokensService $sessions,
        private LastAccessLoader $lastAccess,
        private PracticeAreas $practiceAreas,
        private Handover $handover,
        private Clearer $rememberedRights,
    ) {}

    /**
     * Everybody and everything that can open the CRM at this moment.
     *
     * @return list<array{login: string, name: string, email: string, role: string, practices: list<string>, has_second_step: bool, last_sign_in: ?string}>
     */
    public function list(): array
    {
        $users = $this->entityManager
            ->getRDBRepositoryByClass(User::class)
            ->where(['isActive' => true, 'type!=' => User::TYPE_SYSTEM])
            ->order('userName')
            ->find();
        $accounts = [];

        foreach ($users as $user) {
            $this->lastAccess->process($user, Params::create());

            $accounts[] = [
                'login' => (string) $user->getUserName(),
                'name' => (string) $user->getName(),
                'email' => (string) $user->getEmailAddress(),
                'role' => $this->roleOf($user),
                'practices' => $this->practicesOf($user),
                'has_second_step' => (bool) $this->security($user)->get('auth2FA'),
                'last_sign_in' => $user->get('lastAccess'),
            ];
        }

        return $accounts;
    }

    /**
     * Opens an account or changes it. Whoever gets one sets the password with the link in a mail.
     * When the mail cannot be sent, nothing is changed, and the next run tries again.
     *
     * @param list<string> $practices
     */
    public function save(string $login, string $name, string $email, string $role, array $practices): void
    {
        $user = $this->entityManager->getTransactionManager()->run(
            fn(): User => $this->saveUser($login, $name, $email, $role, $practices),
        );
        // Otherwise the sessions that are open go on with the old role.
        $this->rememberedRights->clearForUser($user);
    }

    /**
     * Ends every session and passes the open work on, or changes nothing when one of the two fails.
     * Without a successor the work goes to the intake manager, who gives out what nobody has.
     *
     * @return array<string, int> How many records of each kind have changed hands.
     */
    public function close(string $login, string $successor): array
    {
        return $this->entityManager->getTransactionManager()->run(function () use ($login, $successor): array {
            $user = $this->get($login);
            $user->set('isActive', false);
            $this->entityManager->saveEntity($user);
            $this->endSessions($user);

            $successorId = $successor === ''
                ? $this->practiceAreas->general()?->get('assignedUserId')
                : $this->get($successor)->getId();

            return $this->handover->run($user->getId(), $successorId === $user->getId() ? null : $successorId);
        });
    }

    /** Ends the sessions and the password. A new one is set with the link in a mail. */
    public function invite(string $login): void
    {
        $user = $this->get($login);
        $this->endSessions($user);
        $this->askForCodeByMail($user);

        try {
            $this->passwords->sendAccessInfoForNewUser($user);
        } catch (SendingError $error) {
            throw new RuntimeException("The invitation for $login was not sent.", previous: $error);
        }
    }

    /**
     * @param list<string> $practices
     */
    private function saveUser(string $login, string $name, string $email, string $role, array $practices): User
    {
        $user = $this->find($login) ?? $this->entityManager->getRDBRepositoryByClass(User::class)->getNew();
        $isOpened = $user->isNew() || !$user->isActive();
        [$firstName, $lastName] = explode(' ', $name, 2);

        $user->setMultiple([
            'userName' => $login,
            'firstName' => $firstName,
            'lastName' => $lastName,
            'emailAddress' => $email,
            'type' => $role === self::ADMIN ? User::TYPE_ADMIN : User::TYPE_REGULAR,
            'isActive' => true,
        ]);
        $this->entityManager->saveEntity($user);
        $this->setRole($user, $role);
        $this->setPractices($user, $practices);

        if ($isOpened) {
            $this->invite($login);
        } elseif ($this->security($user)->get('auth2FAMethod') !== self::BY_APP) {
            $this->askForCodeByMail($user);
        }

        return $user;
    }

    private function endSessions(User $user): void
    {
        $this->sessions->revokeAll($user->getId());

        // An older link in the mailbox would still set a password.
        $requests = $this->entityManager
            ->getRDBRepositoryByClass(PasswordChangeRequest::class)
            ->where(['userId' => $user->getId()])
            ->find();

        foreach ($requests as $request) {
            $this->entityManager->removeEntity($request);
        }
    }

    private function askForCodeByMail(User $user): void
    {
        $security = $this->security($user);
        $security->setMultiple([
            'auth2FA' => true,
            'auth2FAMethod' => self::BY_MAIL,
            'auth2FAEmailAddress' => $user->getEmailAddress(),
            // The key that a lost phone still has.
            'auth2FATotpSecret' => null,
        ]);
        $this->entityManager->saveEntity($security);
    }

    private function security(User $user): UserData
    {
        /** @var UserDataRepository $repository */
        $repository = $this->entityManager->getRepository(UserData::ENTITY_TYPE);

        return $repository->getByUserId($user->getId())
            ?? throw new RuntimeException("The CRM keeps no security settings for {$user->getUserName()}.");
    }

    private function roleOf(User $user): string
    {
        if ($user->isAdmin()) {
            return self::ADMIN;
        }

        if ($user->isApi()) {
            return self::API_KEY;
        }

        $names = [];

        foreach ($this->entityManager->getRelation($user, 'roles')->order('name')->find() as $role) {
            $names[] = $role->get('name');
        }

        return implode(', ', $names);
    }

    private function setRole(User $user, string $name): void
    {
        $relation = $this->entityManager->getRelation($user, 'roles');

        foreach ($relation->find() as $role) {
            if ($role->get('name') !== $name) {
                $relation->unrelate($role);
            }
        }

        if ($name === self::ADMIN) {
            return;
        }

        $role = $this->entityManager->getRDBRepositoryByClass(Role::class)->where(['name' => $name])->findOne()
            ?? throw new RuntimeException("The CRM has no role '$name'.");

        if (!$relation->isRelated($role)) {
            $relation->relate($role);
        }
    }

    /**
     * @return list<string>
     */
    private function practicesOf(User $user): array
    {
        $codes = [];

        foreach ($this->areas(['assignedUserId' => $user->getId()]) as $area) {
            $codes[] = (string) $area->get('code');
        }

        return $codes;
    }

    /**
     * @param list<string> $codes
     */
    private function setPractices(User $user, array $codes): void
    {
        foreach ($this->areas([]) as $area) {
            $isTheirs = $area->get('assignedUserId') === $user->getId();
            $isWanted = in_array($area->get('code'), $codes, true);

            if ($isTheirs !== $isWanted) {
                $area->set('assignedUserId', $isWanted ? $user->getId() : null);
                $this->entityManager->saveEntity($area);
            }
        }
    }

    /**
     * @param array<string, string> $where
     * @return iterable<Entity>
     */
    private function areas(array $where): iterable
    {
        return $this->entityManager->getRDBRepository('PracticeArea')->where($where)->order('code')->find();
    }

    private function find(string $login): ?User
    {
        return $this->entityManager->getRDBRepositoryByClass(User::class)->where(['userName' => $login])->findOne();
    }

    private function get(string $login): User
    {
        return $this->find($login) ?? throw new RuntimeException("The CRM has no user '$login'.");
    }
}
