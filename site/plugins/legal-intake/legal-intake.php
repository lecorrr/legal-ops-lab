<?php

/**
 * Plugin Name: Legal Intake
 * Description: Request forms that hand every request to the CRM and keep it until the CRM has it.
 * Version: 0.1.1
 * Requires at least: 7.0
 * Requires PHP: 8.3
 * Author: lecor
 * License: MIT
 * Update URI: false
 * Text Domain: legal-intake
 * Domain Path: /languages
 */

declare(strict_types=1);

namespace LegalIntake;

use LegalIntake\WordPress\Plugin;

if (!defined('ABSPATH')) {
    exit;
}

require_once __DIR__ . '/autoload.php';

add_action('plugins_loaded', (new Plugin(__FILE__))->register(...));
