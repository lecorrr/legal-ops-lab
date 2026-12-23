<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\Vault;
use WP_CLI;

/** Builds the plugin's parts and connects them to WordPress. */
final readonly class Plugin
{
    public const DELIVER_EVENT = 'legal_intake_deliver';
    public const PURGE_EVENT = 'legal_intake_purge';

    private const EVERY_MINUTE = 'legal_intake_every_minute';

    public function __construct(private string $file) {}

    public function register(): void
    {
        global $wpdb;

        $settings = new Settings();
        $vault = new Vault($settings->secret());
        $table = new SubmissionTable($wpdb);
        $delivery = new Delivery($table, new CrmClient($settings), $vault, $settings);
        $handler = new SubmitHandler($table, $delivery, $vault, new RateLimit($settings->secret()), $settings);
        $post = new PagePost($handler);
        $newsLinks = new NewsLinks($table, $delivery, $vault, $settings);
        $block = new FormBlock(new FormView($post, $settings), $newsLinks, $this->file, $this->version());
        $endpoint = new RestEndpoint($handler, $settings);
        $screen = new AdminScreen($table, $delivery, $vault);
        $personalData = new PersonalData($table, $vault);
        $health = new HealthCheck($delivery, $settings);

        add_action('init', static function () use ($table, $personalData, $health): void {
            $table->createIfNeeded();
            $personalData->register();
            $health->register();
        });
        add_action('init', $block->register(...));
        add_action('rest_api_init', $endpoint->register(...));
        add_action('template_redirect', $post->receive(...));
        add_action('template_redirect', $newsLinks->receive(...));
        add_action('admin_menu', $screen->register(...));
        add_action(AdminScreen::actionName(), $screen->send(...));

        $this->schedule($delivery, $personalData);

        if (defined('WP_CLI') && WP_CLI) {
            WP_CLI::add_command('intake', new Command($table, $delivery, $personalData));
        }
    }

    private function schedule(Delivery $delivery, PersonalData $personalData): void
    {
        add_filter('cron_schedules', static fn(array $schedules): array => [
            ...$schedules,
            self::EVERY_MINUTE => ['interval' => MINUTE_IN_SECONDS, 'display' => 'Every minute'],
        ]);
        add_action(self::DELIVER_EVENT, static fn() => $delivery->deliverDue());
        add_action(self::PURGE_EVENT, static fn() => $personalData->deleteOld());
        add_action('init', static function (): void {
            foreach ([self::DELIVER_EVENT => self::EVERY_MINUTE, self::PURGE_EVENT => 'daily'] as $event => $interval) {
                if (wp_next_scheduled($event) === false) {
                    wp_schedule_event(time(), $interval, $event);
                }
            }
        });
    }

    private function version(): string
    {
        return get_file_data($this->file, ['version' => 'Version'])['version'];
    }
}
