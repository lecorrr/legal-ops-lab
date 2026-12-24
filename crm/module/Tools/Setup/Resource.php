<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Tools\Setup;

use RuntimeException;

/**
 * Reads what the setup commands need: the module's own files, the container's environment and its
 * secrets.
 */
final class Resource
{
    private const DIRECTORY = __DIR__ . '/../../Resources/setup';
    private const INSTRUCTIONS = '/srv/instructions';

    /**
     * @return array<mixed>
     */
    public static function json(string $name): array
    {
        return json_decode(self::read(self::DIRECTORY . "/$name.json"), true, flags: JSON_THROW_ON_ERROR);
    }

    /** @param string $path A file next to the JSON files. */
    public static function text(string $path): string
    {
        return self::read(self::DIRECTORY . "/$path");
    }

    /** One of the files in docs/uk, which the image has with it. */
    public static function instruction(string $name): string
    {
        return self::read(self::INSTRUCTIONS . "/$name.md");
    }

    public static function variable(string $name): string
    {
        $value = getenv($name);

        if ($value === false || $value === '') {
            throw new RuntimeException("The environment variable $name is not set.");
        }

        return $value;
    }

    /** An address for links, without the port when it is the usual one. */
    public static function address(string $variable): string
    {
        return (string) preg_replace('/:443$/', '', self::variable($variable));
    }

    /** The content of the file that the environment variable names, as Docker secrets are passed. */
    public static function secret(string $variable): string
    {
        $path = self::variable($variable);
        $value = trim(self::read($path));

        if ($value === '') {
            throw new RuntimeException("The file named in $variable, $path, is empty.");
        }

        return $value;
    }

    private static function read(string $path): string
    {
        $content = is_readable($path) ? file_get_contents($path) : false;

        if ($content === false) {
            throw new RuntimeException("Cannot read $path.");
        }

        return $content;
    }
}
