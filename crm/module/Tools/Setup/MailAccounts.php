<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Setup;

use Espo\Core\Utils\Crypt;
use Espo\Entities\InboundEmail;
use Espo\Modules\Legal\Classes\Mail\OwnAddress;
use Espo\ORM\Entity;
use Espo\ORM\EntityManager;

/** The accounts at the firm's mail server through which the CRM sends. */
class MailAccounts
{
    public function __construct(
        private Records $records,
        private EntityManager $entityManager,
        private Crypt $crypt,
    ) {}

    /**
     * @param string $passwordVariable The environment variable that names the file with the password.
     * @param array<string, mixed> $values
     * @return array{Entity, bool} The account and whether anything was written.
     */
    public function ensure(string $address, string $name, string $passwordVariable, array $values = []): array
    {
        [$account, $isChanged] = $this->records->ensure(InboundEmail::ENTITY_TYPE, ['emailAddress' => $address], [
            'name' => $name,
            'status' => 'Active',
            'useImap' => false,
            'useSmtp' => true,
            'smtpHost' => Resource::variable('LEGAL_SMTP_HOST'),
            'smtpPort' => (int) Resource::variable('LEGAL_SMTP_PORT'),
            'smtpAuth' => true,
            'smtpUsername' => $address,
            'smtpSecurity' => 'SSL',
            'smtpHandler' => OwnAddress::class,
            ...$values,
        ]);

        // The CRM stores passwords encrypted, and the same one looks different every time.
        $password = Resource::secret($passwordVariable);
        $stored = $account->get('smtpPassword');

        if (!$stored || $this->crypt->decrypt($stored) !== $password) {
            $account->set('smtpPassword', $this->crypt->encrypt($password));
            $this->entityManager->saveEntity($account);
            $isChanged = true;
        }

        return [$account, $isChanged];
    }
}
