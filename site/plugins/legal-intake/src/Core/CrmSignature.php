<?php

declare(strict_types=1);

namespace LegalIntake\Core;

/** EspoCRM's HMAC authentication: the secret signs the call and is never sent. */
final class CrmSignature
{
    public static function header(
        string $method,
        string $path,
        string $apiKey,
        #[\SensitiveParameter]
        string $secret,
    ): string {
        return base64_encode($apiKey . ':' . hash_hmac('sha256', "$method /$path", $secret));
    }
}
