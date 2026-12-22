<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Intake;

use Espo\Modules\Legal\Entities\Inquiry;
use Espo\ORM\Entity;
use Espo\ORM\EntityManager;

class PracticeAreas
{
    private const ENTITY_TYPE = 'PracticeArea';

    /** The area for requests that fit nowhere else. Its responsible user is the intake manager. */
    private const GENERAL_CODE = 'other';

    public function __construct(private EntityManager $entityManager) {}

    public function forInquiry(Inquiry $inquiry): ?Entity
    {
        $id = $inquiry->text('practiceAreaId');
        $code = $inquiry->text('practiceAreaCode');

        $area = $id === ''
            ? $this->findByCode($code)
            : $this->entityManager->getEntityById(self::ENTITY_TYPE, $id);

        return $area ?? $this->general();
    }

    public function general(): ?Entity
    {
        return $this->findByCode(self::GENERAL_CODE);
    }

    private function findByCode(string $code): ?Entity
    {
        if ($code === '') {
            return null;
        }

        return $this->entityManager
            ->getRDBRepository(self::ENTITY_TYPE)
            ->where(['code' => $code])
            ->findOne();
    }
}
