<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Hooks\Inquiry;

use Espo\Core\Field\DateTime;
use Espo\Core\Hook\Hook\BeforeSave;
use Espo\Modules\Legal\Entities\Inquiry;
use Espo\ORM\Entity;
use Espo\ORM\Repository\Option\SaveOptions;

/**
 * @implements BeforeSave<Inquiry>
 */
class FirstResponse implements BeforeSave
{
    public function beforeSave(Entity $entity, SaveOptions $options): void
    {
        $leftNew = !$entity->isNew()
            && $entity->isAttributeChanged('status')
            && $entity->getFetched('status') === Inquiry::STATUS_NEW;

        if ($leftNew && $entity->get('firstResponseAt') === null) {
            $entity->set('firstResponseAt', DateTime::createNow()->toString());
        }
    }
}
