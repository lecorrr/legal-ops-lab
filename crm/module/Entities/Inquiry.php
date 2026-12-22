<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Entities;

use Espo\Core\ORM\Entity;

/**
 * One request from a person, as it arrived. Name, email and phone stay as they were typed,
 * so nothing is refused or lost over a format; the lead gets the cleaned-up values.
 */
class Inquiry extends Entity
{
    public const ENTITY_TYPE = 'Inquiry';

    public const STATUS_NEW = 'New';
    public const STATUS_SPAM = 'Spam';

    public const CONFLICT_NOT_CHECKED = 'Not Checked';
    public const CONFLICT_CLEAR = 'Clear';
    public const CONFLICT_REVIEW = 'Review';

    public const CHANNEL_WEBSITE = 'Website';

    /** The value of a text field with the spaces around it removed; an empty string when it is not set. */
    public function text(string $field): string
    {
        $value = $this->get($field);

        return is_string($value) ? trim($value) : '';
    }
}
