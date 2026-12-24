<?php

/**
 * Plugin Name: Fictio site
 * Description: What belongs to this site and not to its look: languages, search engines, mail, protection, staff.
 */

declare(strict_types=1);

namespace Fictio;

use WP_CLI;

if (!defined('ABSPATH')) {
    exit;
}

foreach (['Language', 'Translations', 'Articles', 'LanguageBlocks', 'Slugs', 'Seo', 'Redirects', 'Mail', 'Protection', 'SecondStep', 'StaffAccounts'] as $part) {
    require_once __DIR__ . "/fictio/$part.php";
}

Language::register();
Translations::register();
Articles::register();
LanguageBlocks::register();
Slugs::register();
Seo::register();
Redirects::register();
Mail::register();
Protection::register();
SecondStep::register();
StaffAccounts::register();

if (defined('WP_CLI') && WP_CLI) {
    require_once __DIR__ . '/fictio/ContentFile.php';
    require_once __DIR__ . '/fictio/ContentCommand.php';
    require_once __DIR__ . '/fictio/StaffCommand.php';

    WP_CLI::add_command('fictio content', ContentCommand::class);
    WP_CLI::add_command('fictio staff', StaffCommand::class);
}
