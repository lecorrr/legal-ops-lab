<?php

declare(strict_types=1);

namespace LegalIntake\Core;

/** Where the visitor came from. */
final readonly class Origin
{
    private const MAX_URL_LENGTH = 500;
    private const MAX_TAG_LENGTH = 100;

    public function __construct(
        public string $page,
        public string $referrer = '',
        public string $utmSource = '',
        public string $utmMedium = '',
        public string $utmCampaign = '',
    ) {}

    /**
     * @param array<mixed> $input
     */
    public static function fromInput(array $input): self
    {
        return new self(
            page: self::url($input['page'] ?? ''),
            referrer: self::url($input['referrer'] ?? ''),
            utmSource: self::tag($input['utm_source'] ?? ''),
            utmMedium: self::tag($input['utm_medium'] ?? ''),
            utmCampaign: self::tag($input['utm_campaign'] ?? ''),
        );
    }

    /** The address without its query: search words and ids of other sites are not ours to keep. */
    private static function url(mixed $value): string
    {
        $url = is_string($value) ? (string) strtok(trim($value), '?#') : '';
        $isWebAddress = preg_match('#^https?://[^\s<>"]+$#i', $url) === 1;

        return $isWebAddress ? mb_substr($url, 0, self::MAX_URL_LENGTH) : '';
    }

    private static function tag(mixed $value): string
    {
        $tag = is_string($value) ? trim((string) preg_replace('/[^\p{L}\p{N}\s._\-]+/u', '', $value)) : '';

        return mb_substr($tag, 0, self::MAX_TAG_LENGTH);
    }
}
