<?php

declare(strict_types=1);

use LegalIntake\WordPress\Plugin;
use LegalIntake\WordPress\SubmissionTable;

if (!defined('WP_UNINSTALL_PLUGIN')) {
    exit;
}

require_once __DIR__ . '/autoload.php';

global $wpdb;

(new SubmissionTable($wpdb))->drop();
wp_clear_scheduled_hook(Plugin::DELIVER_EVENT);
wp_clear_scheduled_hook(Plugin::PURGE_EVENT);
