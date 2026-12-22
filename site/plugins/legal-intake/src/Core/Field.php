<?php

declare(strict_types=1);

namespace LegalIntake\Core;

final readonly class Field
{
    /**
     * @param list<string> $choices
     */
    public function __construct(
        public string $name,
        public FieldType $type,
        public bool $isRequired = false,
        public int $maxLength = 200,
        public array $choices = [],
    ) {}
}
