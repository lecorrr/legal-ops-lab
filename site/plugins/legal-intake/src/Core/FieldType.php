<?php

declare(strict_types=1);

namespace LegalIntake\Core;

enum FieldType
{
    case Text;
    case LongText;
    case Email;
    case Phone;
    case Choice;
    case Consent;
}
