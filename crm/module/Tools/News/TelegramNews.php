<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\News;

use Espo\Core\Field\DateTime;
use Espo\Modules\Crm\Entities\Campaign;
use Espo\Modules\Legal\Entities\TelegramReader;
use Espo\ORM\EntityManager;
use Espo\ORM\Name\Attribute;

/**
 * Who reads the news in Telegram, and who gets the next issue. The automation carries the messages
 * and decides nothing: it reports who came and went, and asks for the next batch.
 */
class TelegramNews
{
    /**
     * Telegram takes about 30 messages in a second from a bot, and the automation sends a batch as
     * fast as it can. With a batch every minute this makes 1,500 readers in an hour.
     */
    private const BATCH_SIZE = 25;

    public function __construct(private EntityManager $entityManager) {}

    public function join(string $chat, string $name): void
    {
        $reader = $this->find($chat) ?? $this->entityManager->getRDBRepositoryByClass(TelegramReader::class)->getNew();

        if ($reader->get('status') === TelegramReader::STATUS_READING && !$reader->isNew()) {
            return;
        }

        $reader->setMultiple([
            'chat' => $chat,
            'name' => mb_substr(trim($name), 0, 100) ?: $chat,
            'status' => TelegramReader::STATUS_READING,
            'agreedAt' => DateTime::createNow()->toString(),
            'leftAt' => null,
        ]);
        $this->entityManager->saveEntity($reader);
    }

    public function leave(string $chat, string $status): void
    {
        $reader = $this->find($chat);

        if ($reader === null || $reader->get('status') !== TelegramReader::STATUS_READING) {
            return;
        }

        $reader->setMultiple(['status' => $status, 'leftAt' => DateTime::createNow()->toString()]);
        $this->entityManager->saveEntity($reader);
    }

    /**
     * The readers are noted before the messages leave. A fault on the way costs somebody one issue,
     * but nobody gets the same one twice.
     *
     * @return array{text: string, chats: list<string>}
     */
    public function takeBatch(): array
    {
        return $this->entityManager->getTransactionManager()->run(function (): array {
            $issue = $this->nextIssue();

            if ($issue === null) {
                return ['text' => '', 'chats' => []];
            }

            $chats = $this->takeReaders($issue->getId());

            $issue->set('telegramSentCount', (int) $issue->get('telegramSentCount') + count($chats));
            $issue->set(
                'telegramStatus',
                count($chats) === self::BATCH_SIZE ? TelegramIssue::STATUS_SENDING : TelegramIssue::STATUS_SENT,
            );
            $this->entityManager->saveEntity($issue);

            return ['text' => htmlspecialchars((string) $issue->get('telegramText'), ENT_NOQUOTES), 'chats' => $chats];
        });
    }

    /** Locked, so that of two rounds at the same time one waits for the other. */
    private function nextIssue(): ?Campaign
    {
        return $this->entityManager
            ->getRDBRepositoryByClass(Campaign::class)
            ->forUpdate()
            ->where([
                'telegramStatus' => [TelegramIssue::STATUS_PLANNED, TelegramIssue::STATUS_SENDING],
                'telegramSendAt<=' => DateTime::createNow()->toString(),
                'status!=' => Campaign::STATUS_INACTIVE,
            ])
            ->order('telegramSendAt')
            ->findOne();
    }

    /**
     * @return list<string>
     */
    private function takeReaders(string $issueId): array
    {
        $readers = $this->entityManager
            ->getRDBRepositoryByClass(TelegramReader::class)
            ->where([
                'status' => TelegramReader::STATUS_READING,
                'OR' => [['lastIssueId' => null], ['lastIssueId!=' => $issueId]],
            ])
            ->order('agreedAt')
            ->limit(0, self::BATCH_SIZE)
            ->find();
        $chats = [];

        foreach ($readers as $reader) {
            $chats[$reader->getId()] = (string) $reader->get('chat');
        }

        if ($chats !== []) {
            $this->entityManager->getQueryExecutor()->execute(
                $this->entityManager->getQueryBuilder()
                    ->update()
                    ->in(TelegramReader::ENTITY_TYPE)
                    ->set(['lastIssueId' => $issueId])
                    ->where([Attribute::ID => array_keys($chats)])
                    ->build(),
            );
        }

        return array_values($chats);
    }

    private function find(string $chat): ?TelegramReader
    {
        return $this->entityManager
            ->getRDBRepositoryByClass(TelegramReader::class)
            ->where(['chat' => $chat])
            ->findOne();
    }
}
