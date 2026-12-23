<?php

declare(strict_types=1);

namespace Fictio;

use WP_CLI;

/**
 * The accounts of the staff, for the program in staff/. Reads and writes JSON.
 */
final class StaffCommand
{
    /** Everybody who has an account. */
    public function list(): void
    {
        self::answer(StaffAccounts::list());
    }

    /** Opens or changes an account: {"login": …, "name": …, "email": …, "role": …} */
    public function save(): void
    {
        $data = self::input();
        StaffAccounts::save($data['login'], $data['name'], $data['email'], $data['role']);
    }

    /** Deletes an account: {"login": …, "successor": …}. Answers how many pages have moved. */
    public function close(): void
    {
        $data = self::input();
        self::answer(StaffAccounts::close($data['login'], $data['successor']));
    }

    /** Ends the sessions and the password, and sends a link to set a new one: {"login": …} */
    public function invite(): void
    {
        StaffAccounts::invite(self::input()['login']);
    }

    /**
     * @return array<string, string>
     */
    private static function input(): array
    {
        return json_decode((string) stream_get_contents(STDIN), true, flags: JSON_THROW_ON_ERROR);
    }

    private static function answer(mixed $result): void
    {
        WP_CLI::line(json_encode($result, JSON_UNESCAPED_UNICODE | JSON_THROW_ON_ERROR));
    }
}
