<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Setup;

use Espo\Core\Utils\SystemUser;
use Espo\Modules\Crm\Entities\KnowledgeBaseArticle;
use Espo\Modules\Legal\Domain\Instruction;
use Espo\ORM\EntityManager;
use Generator;

/**
 * The firm's instructions as articles of the knowledge base, where colleagues read them and the
 * assistant looks for answers. They follow docs/uk until somebody changes one in the CRM. From then
 * on it belongs to that person.
 */
class Knowledge
{
    public function __construct(
        private Records $records,
        private EntityManager $entityManager,
        private SystemUser $systemUser,
    ) {}

    /**
     * @return Generator<string> What was changed, one line each.
     */
    public function run(): Generator
    {
        $instructions = [];
        $titles = [];

        foreach (Resource::json('instructions') as $name) {
            $instructions[$name] = new Instruction($name, Resource::instruction($name));
            $titles[$name] = $instructions[$name]->title();
        }

        foreach (array_values($instructions) as $place => $instruction) {
            if ($this->belongsToSomebody($instruction->id())) {
                continue;
            }

            [, $isChanged] = $this->records->ensure(
                KnowledgeBaseArticle::ENTITY_TYPE,
                ['id' => $instruction->id()],
                [
                    'name' => $instruction->title(),
                    'status' => KnowledgeBaseArticle::STATUS_PUBLISHED,
                    'language' => 'uk_UA',
                    'order' => $place + 1,
                    'body' => $instruction->body(Resource::address('ESPOCRM_SITE_URL'), $titles),
                ],
            );

            if ($isChanged) {
                yield "instruction {$instruction->title()}";
            }
        }
    }

    private function belongsToSomebody(string $id): bool
    {
        $changedBy = $this->entityManager
            ->getRDBRepository(KnowledgeBaseArticle::ENTITY_TYPE)
            ->where(['id' => $id])
            ->findOne()
            ?->get('modifiedById');

        return $changedBy !== null && $changedBy !== $this->systemUser->getId();
    }
}
