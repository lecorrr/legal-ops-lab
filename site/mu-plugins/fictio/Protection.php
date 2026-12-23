<?php

declare(strict_types=1);

namespace Fictio;

use WP_Admin_Bar;
use WP_Error;
use WP_REST_Request;
use WP_User;

/** Closes what this site does not use and slows down password guessing. */
final class Protection
{
    private const MAX_FAILED_LOGINS = 5;
    private const LOCK_SECONDS = 900;
    private const SHORTEST_PASSWORD = 12;

    private static string $scriptNonce = '';

    public static function register(): void
    {
        remove_action('wp_head', 'wp_generator');
        remove_action('wp_head', 'rsd_link');
        add_filter('the_generator', '__return_empty_string');
        add_filter('xmlrpc_enabled', '__return_false');
        // They open the API without the second step.
        add_filter('wp_is_application_passwords_available', '__return_false');
        add_filter('comments_open', '__return_false');
        add_filter('pings_open', '__return_false');
        add_action('admin_menu', static fn() => remove_menu_page('edit-comments.php'));
        add_action('admin_bar_menu', static fn(WP_Admin_Bar $bar) => $bar->remove_node('comments'), 100);

        add_filter('rest_pre_dispatch', self::hideStaffNames(...), 10, 3);
        add_action('template_redirect', self::refuseAuthorProbe(...), 0);

        add_filter('authenticate', self::refuseLockedAddress(...), 100);
        add_action('wp_login_failed', self::countFailedLogin(...));
        add_filter('login_errors', self::hideReason(...));
        add_action('validate_password_reset', self::refuseShortPassword(...));
        add_action('user_profile_update_errors', self::refuseShortPassword(...));

        add_action('send_headers', self::sendContentPolicy(...));
        add_filter('wp_inline_script_attributes', self::addNonce(...));
        add_filter('wp_script_attributes', self::addNonce(...));

        add_filter('site_status_tests', self::dropUpdateTests(...));
    }

    /** The list of users would give half of every login to anyone who asks. */
    private static function hideStaffNames(mixed $result, mixed $server, WP_REST_Request $request): mixed
    {
        return str_starts_with($request->get_route(), '/wp/v2/users') && !is_user_logged_in()
            ? new WP_Error('rest_forbidden', 'Sign in to see users.', ['status' => 401])
            : $result;
    }

    /** "/?author=1" would redirect to a page with the user's login in its address. */
    private static function refuseAuthorProbe(): void
    {
        if (isset($_GET['author'])) {
            wp_die('', '', ['response' => 404]);
        }
    }

    private static function refuseLockedAddress(WP_User|WP_Error|null $user): WP_User|WP_Error|null
    {
        return (int) get_transient(self::counterName()) >= self::MAX_FAILED_LOGINS
            ? new WP_Error('fictio_locked', 'Too many attempts.')
            : $user;
    }

    private static function countFailedLogin(): void
    {
        $name = self::counterName();

        set_transient($name, (int) get_transient($name) + 1, self::LOCK_SECONDS);
    }

    /** Whoever guesses should not learn whether the name was right. */
    private static function hideReason(string $errors): string
    {
        $isChoosingPassword = in_array($_REQUEST['action'] ?? '', ['rp', 'resetpass'], true);

        return $isChoosingPassword
            ? $errors
            : __('The user name or the password is wrong, or there were too many attempts. Try again in 15 minutes.', 'fictio');
    }

    private static function refuseShortPassword(WP_Error $errors): void
    {
        $length = mb_strlen((string) wp_unslash($_POST['pass1'] ?? ''));

        if ($length > 0 && $length < self::SHORTEST_PASSWORD) {
            $errors->add('fictio_short', sprintf(__('The password is too short. It needs %d characters, and a few words in a row are easy to remember.', 'fictio'), self::SHORTEST_PASSWORD));
        }
    }

    private static function counterName(): string
    {
        return 'fictio_login_' . substr(wp_hash((string) ($_SERVER['REMOTE_ADDR'] ?? '')), 0, 20);
    }

    /** Pages for visitors run only the site's own scripts and cannot be framed by another site. */
    private static function sendContentPolicy(): void
    {
        if (is_admin() || headers_sent()) {
            return;
        }

        $nonce = self::scriptNonce();

        header("Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-$nonce'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'");
    }

    /**
     * @param array<string, string|bool> $attributes
     * @return array<string, string|bool>
     */
    private static function addNonce(array $attributes): array
    {
        return is_admin() ? $attributes : [...$attributes, 'nonce' => self::scriptNonce()];
    }

    private static function scriptNonce(): string
    {
        return self::$scriptNonce = self::$scriptNonce ?: bin2hex(random_bytes(16));
    }

    /**
     * Site Health would call it a fault that WordPress does not update itself. Here an update is
     * a new image, tested before it is released.
     *
     * @param array<string, array<string, mixed>> $tests
     * @return array<string, array<string, mixed>>
     */
    private static function dropUpdateTests(array $tests): array
    {
        unset($tests['async']['background_updates'], $tests['direct']['plugin_theme_auto_updates']);

        return $tests;
    }
}
