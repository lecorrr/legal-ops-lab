<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\Problem;

final readonly class SubmitResult
{
    /** The form was open for too long or its token was not made here: it needs a new token. */
    public const STALE = 'stale';
    public const TOO_FAST = 'too_fast';
    public const TOO_MANY = 'too_many';

    /**
     * @param int<100, 599> $httpStatus
     * @param array<string, Problem> $problems By field.
     * @param self::*|'' $error What is wrong with the form as a whole.
     */
    private function __construct(
        public int $httpStatus,
        public array $problems = [],
        public string $error = '',
    ) {}

    public static function accepted(): self
    {
        return new self(201);
    }

    /**
     * @param array<string, Problem> $problems
     */
    public static function invalid(array $problems): self
    {
        return new self(422, $problems);
    }

    /**
     * @param int<400, 599> $httpStatus
     * @param self::* $error
     */
    public static function failed(int $httpStatus, string $error): self
    {
        return new self($httpStatus, error: $error);
    }

    public function isAccepted(): bool
    {
        return $this->httpStatus === 201;
    }
}
