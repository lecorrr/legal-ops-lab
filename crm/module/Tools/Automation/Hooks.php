<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Automation;

use Espo\Core\Utils\Util;
use Espo\Core\Webhook\Manager;
use Espo\Entities\User;
use Espo\Entities\Webhook;
use Espo\Modules\Legal\Classes\Authentication\ProgramsDoTheirWork;
use Espo\Modules\Legal\Tools\Setup\Records;
use Espo\ORM\EntityManager;
use RuntimeException;

/**
 * Who is told about a new inquiry: the firm's own automation, and services such as Make and Zapier.
 *
 * Every hook belongs to the user "automation", and EspoCRM sends only what that user may read. A
 * hook made by hand in the admin area belongs to nobody and would send the client's name and story.
 */
class Hooks
{
    private const EVENT = 'Inquiry.create';

    public function __construct(
        private Records $records,
        private EntityManager $entityManager,
        private Manager $manager,
    ) {}

    /** @return bool Whether anything was written. */
    public function ensure(string $url, string $key): bool
    {
        $which = ['event' => self::EVENT, 'url' => $url];
        $owner = ['userId' => $this->owner()->getId()];
        // EspoCRM gives a new hook a key of its own choice, so it is created first and set up then.
        $this->records->createMissing(Webhook::ENTITY_TYPE, $which, $owner);
        [, $isChanged] = $this->records->ensure(Webhook::ENTITY_TYPE, $which, [
            ...$owner,
            'secretKey' => $key,
            'isActive' => true,
        ]);

        if ($isChanged) {
            $this->manager->addEvent(self::EVENT);
        }

        return $isChanged;
    }

    /** @return string The key with which the CRM signs what it sends there. */
    public function add(string $url): string
    {
        $key = $this->find($url)?->getSecretKey() ?? Util::generateSecretKey();
        $this->ensure($url, $key);

        return $key;
    }

    public function remove(string $url): void
    {
        $hook = $this->find($url) ?? throw new RuntimeException("Nothing is sent to $url.");

        $this->entityManager->removeEntity($hook);
        $this->manager->removeEvent(self::EVENT);
    }

    /**
     * @return list<string>
     */
    public function addresses(): array
    {
        $hooks = $this->entityManager
            ->getRDBRepositoryByClass(Webhook::class)
            ->where(['event' => self::EVENT, 'isActive' => true])
            ->order('createdAt')
            ->find();
        $addresses = [];

        foreach ($hooks as $hook) {
            $addresses[] = (string) $hook->getUrl();
        }

        return $addresses;
    }

    private function find(string $url): ?Webhook
    {
        return $this->entityManager
            ->getRDBRepositoryByClass(Webhook::class)
            ->where(['event' => self::EVENT, 'url' => $url])
            ->findOne();
    }

    private function owner(): User
    {
        return $this->entityManager
            ->getRDBRepositoryByClass(User::class)
            ->where(['userName' => ProgramsDoTheirWork::AUTOMATION])
            ->findOne()
            ?? throw new RuntimeException('The user "automation" is not in the CRM: run legal:setup first.');
    }
}
