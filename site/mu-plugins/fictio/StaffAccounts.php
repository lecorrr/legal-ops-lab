<?php

declare(strict_types=1);

namespace Fictio;

use RuntimeException;
use WP_Error;
use WP_Session_Tokens;
use WP_User;

/**
 * The accounts of the people who work on the site. staff/people.toml decides who has one, and the
 * program beside that list brings the site to it through "wp fictio staff".
 */
final class StaffAccounts
{
    /** The account from the installation. The repository keeps its password in secrets/. */
    public const EMERGENCY = 'admin';

    private const LAST_SIGN_IN = 'fictio_last_sign_in';

    public static function register(): void
    {
        add_action('wp_login', static function (string $login, WP_User $user): void {
            // For the others the password is only the first half.
            if (!SecondStep::isAskedOf($user)) {
                self::noteSignIn($user);
            }
        }, 10, 2);
        add_action('two_factor_user_authenticated', self::noteSignIn(...));
    }

    /**
     * @return list<array{login: string, name: string, email: string, role: string, has_second_step: bool, last_sign_in: ?string}>
     */
    public static function list(): array
    {
        $accounts = [];

        foreach (get_users(['orderby' => 'login']) as $user) {
            $accounts[] = [
                'login' => $user->user_login,
                'name' => $user->display_name,
                'email' => $user->user_email,
                'role' => implode(', ', $user->roles),
                'has_second_step' => SecondStep::isAskedOf($user),
                'last_sign_in' => (string) get_user_meta($user->ID, self::LAST_SIGN_IN, true) ?: null,
            ];
        }

        return $accounts;
    }

    /**
     * Opens an account or changes it. Whoever gets one sets the password with the link in a mail.
     * When the mail cannot be sent, there is no account, and the next run tries again.
     */
    public static function save(string $login, string $name, string $email, string $role): void
    {
        $user = get_user_by('login', $login);
        [$firstName, $lastName] = explode(' ', $name, 2);
        $data = [
            'user_login' => $login,
            'user_email' => $email,
            'display_name' => $name,
            'first_name' => $firstName,
            'last_name' => $lastName,
            'role' => $role,
        ];

        if ($user) {
            self::check(wp_update_user(['ID' => $user->ID, ...$data]));

            return;
        }

        $id = self::check(wp_insert_user([...$data, 'user_pass' => wp_generate_password(48)]));

        try {
            self::invite($login);
        } catch (RuntimeException $error) {
            wp_delete_user($id);

            throw $error;
        }
    }

    /**
     * Deletes the account, and the open sessions with it. The pages and articles go to the
     * successor, or to the emergency account when there is none.
     */
    public static function close(string $login, string $successor): int
    {
        $user = self::get($login);
        $heir = self::get($successor ?: self::EMERGENCY);
        $number = (int) count_user_posts($user->ID, ['page', 'post']);

        if (!wp_delete_user($user->ID, $heir->ID)) {
            throw new RuntimeException("WordPress did not delete $login.");
        }

        return $number;
    }

    /** Ends the sessions and the password. A new one is set with the link in a mail. */
    public static function invite(string $login): void
    {
        $user = self::get($login);
        wp_set_password(wp_generate_password(48), $user->ID);
        WP_Session_Tokens::get_instance($user->ID)->destroy_all();
        SecondStep::reset($user);

        $key = self::check(get_password_reset_key($user));
        $link = add_query_arg(['action' => 'rp', 'key' => $key, 'login' => $login], wp_login_url());
        $text = sprintf(__("Hello!\n\nThis is your access to the firm's website. Your login: %1\$s\n\nSet a password: %2\$s\nThe link works for one day and only once. If it no longer does, choose \"Lost your password?\" on the sign-in page.\n\nAt every sign-in the site asks for a code besides the password. It comes to this address.", 'fictio'), $login, $link);

        if (!wp_mail($user->user_email, __('Your access to the website', 'fictio'), $text)) {
            throw new RuntimeException("The invitation for $login was not sent.");
        }
    }

    private static function noteSignIn(WP_User $user): void
    {
        update_user_meta($user->ID, self::LAST_SIGN_IN, current_time('mysql', true));
    }

    private static function get(string $login): WP_User
    {
        return get_user_by('login', $login) ?: throw new RuntimeException("The site has no user '$login'.");
    }

    /**
     * @template T
     * @param T|WP_Error $result
     * @return T
     */
    private static function check(mixed $result): mixed
    {
        return $result instanceof WP_Error ? throw new RuntimeException($result->get_error_message()) : $result;
    }
}
