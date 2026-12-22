<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Hooks\Inquiry;

use Espo\Core\Hook\Hook\BeforeSave;
use Espo\Modules\Legal\Entities\Inquiry;
use Espo\Modules\Legal\Tools\Intake\InquiryReceiver;
use Espo\ORM\Entity;
use Espo\ORM\Repository\Option\SaveOptions;

/**
 * Runs before the inquiry is saved, whichever way it came in. An inquiry that is in the
 * database therefore always has its lead or contact: if creating the lead fails, the inquiry
 * is not saved either and the sender tries again.
 *
 * @implements BeforeSave<Inquiry>
 */
class Receive implements BeforeSave
{
    /** Before the hook that sends assignment notifications. */
    public static int $order = 5;

    public function __construct(private InquiryReceiver $receiver) {}

    public function beforeSave(Entity $entity, SaveOptions $options): void
    {
        if ($entity->isNew() && $entity->get('status') !== Inquiry::STATUS_SPAM) {
            $this->receiver->receive($entity);
        }
    }
}
