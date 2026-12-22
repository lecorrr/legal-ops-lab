<?php

declare(strict_types=1);

namespace LegalIntake\Core;

use JsonException;
use RuntimeException;

/**
 * Requests wait in the database encrypted. The key is not in the database, so a copy of it
 * given to a contractor or left in a backup shows nothing of what people wrote.
 */
final readonly class Vault
{
    private string $key;

    public function __construct(#[\SensitiveParameter] string $secret)
    {
        $this->key = hash_hmac('sha256', 'legal-intake payload', $secret, binary: true);
    }

    /**
     * @param array<string, string> $data
     */
    public function lock(array $data): string
    {
        $nonce = random_bytes(SODIUM_CRYPTO_SECRETBOX_NONCEBYTES);
        $text = json_encode($data, JSON_THROW_ON_ERROR | JSON_UNESCAPED_UNICODE);

        return base64_encode($nonce . sodium_crypto_secretbox($text, $nonce, $this->key));
    }

    /**
     * @return array<string, string>
     */
    public function unlock(string $locked): array
    {
        $bytes = (string) base64_decode($locked, strict: true);
        $nonce = substr($bytes, 0, SODIUM_CRYPTO_SECRETBOX_NONCEBYTES);
        $isComplete = strlen($bytes) > SODIUM_CRYPTO_SECRETBOX_NONCEBYTES + SODIUM_CRYPTO_SECRETBOX_MACBYTES;
        $text = $isComplete
            ? sodium_crypto_secretbox_open(substr($bytes, strlen($nonce)), $nonce, $this->key)
            : false;

        if (!is_string($text)) {
            throw new RuntimeException('The stored request cannot be decrypted: the site secret has changed.');
        }

        try {
            return json_decode($text, true, flags: JSON_THROW_ON_ERROR);
        } catch (JsonException $e) {
            throw new RuntimeException('The stored request is not valid JSON.', previous: $e);
        }
    }

    /** Finds a person's requests by address without keeping the address itself in the open. */
    public function fingerprint(string $email): string
    {
        return hash_hmac('sha256', mb_strtolower(trim($email)), $this->key);
    }
}
