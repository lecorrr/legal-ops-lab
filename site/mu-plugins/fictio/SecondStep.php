<?php

declare(strict_types=1);

namespace Fictio;

use Two_Factor_Core;
use WP_User;

/**
 * Whoever works on the site types a code besides the password. It comes by mail, until somebody
 * chooses an app on their phone in their profile.
 */
final class SecondStep
{
    private const BY_MAIL = 'Two_Factor_Email';
    private const BY_APP = 'Two_Factor_Totp';

    /** What the plugin knows about a person begins with this. */
    private const PLUGIN_DATA = '_two_factor_';

    public static function register(): void
    {
        require_once WPMU_PLUGIN_DIR . '/two-factor/two-factor.php';

        add_filter('two_factor_enabled_providers_for_user', self::byMailUnlessChosen(...), 20, 2);
        add_filter('two_factor_primary_provider_for_user', self::byAppOnceItIsThere(...), 10, 2);
        add_action('init', self::translate(...));
        // On this page an administrator could switch the second step off for everybody.
        add_action('init', static fn() => remove_action('admin_menu', 'two_factor_add_settings_page'), 20);
    }

    public static function isAskedOf(WP_User $user): bool
    {
        return Two_Factor_Core::is_user_using_two_factor($user);
    }

    /**
     * Forgets the phone, the recovery codes and every code that was sent. The next one comes by mail.
     */
    public static function reset(WP_User $user): void
    {
        foreach (array_keys((array) get_user_meta($user->ID)) as $key) {
            if (str_starts_with((string) $key, self::PLUGIN_DATA)) {
                delete_metadata('user', absint($user->ID), (string) $key);
            }
        }
    }

    /**
     * @param list<string> $chosen
     * @return list<string>
     */
    private static function byMailUnlessChosen(array $chosen, int $userId): array
    {
        $user = get_userdata($userId);

        // The code would not arrive while the mail is down, and this account is for such days. Its
        // password is in a file on the server, and whoever reads that can do anything there.
        if ($user && $user->user_login === StaffAccounts::EMERGENCY) {
            return [];
        }

        return $chosen ?: [self::BY_MAIL];
    }

    /** The plugin would go on asking for the mailed code, until somebody finds the setting for it. */
    private static function byAppOnceItIsThere(string $first, int $userId): string
    {
        $ways = Two_Factor_Core::get_available_providers_for_user($userId);
        $hasApp = is_array($ways) && isset($ways[self::BY_APP]);
        $hasDecided = (bool) get_user_meta($userId, Two_Factor_Core::PROVIDER_USER_META_KEY, true);

        return $hasApp && !$hasDecided ? self::BY_APP : $first;
    }

    private static function translate(): void
    {
        if (determine_locale() === 'uk') {
            // WordPress reads two-factor-uk.l10n.php when it is asked for this name.
            load_textdomain('two-factor', __DIR__ . '/translations/two-factor-uk.mo');
        }
    }
}
