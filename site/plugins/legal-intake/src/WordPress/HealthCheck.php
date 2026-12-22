<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

/** Adds the delivery of requests to Tools, Site Health. */
final readonly class HealthCheck
{
    public function __construct(
        private Delivery $delivery,
        private Settings $settings,
    ) {}

    public function register(): void
    {
        add_filter('site_status_tests', function (array $tests): array {
            $tests['direct']['legal_intake'] = [
                'label' => __('Requests reach the CRM', 'legal-intake'),
                'test' => $this->run(...),
            ];

            return $tests;
        });
    }

    /**
     * @return array<string, mixed>
     */
    private function run(): array
    {
        [$status, $label, $description] = match (true) {
            !$this->settings->isCrmConfigured() => [
                'critical',
                __('The CRM is not connected', 'legal-intake'),
                __('Requests are kept on the website. Set LEGAL_INTAKE_CRM_URL and the key in wp-config.php.', 'legal-intake'),
            ],
            $this->delivery->isStuck() => [
                'critical',
                __('Requests are not reaching the CRM', 'legal-intake'),
                __('Some requests have waited longer than 15 minutes or were refused. The list of requests shows the reason.', 'legal-intake'),
            ],
            default => [
                'good',
                __('Requests reach the CRM', 'legal-intake'),
                __('No request is waiting longer than 15 minutes.', 'legal-intake'),
            ],
        };

        return [
            'label' => $label,
            'status' => $status,
            'badge' => ['label' => __('Requests', 'legal-intake'), 'color' => 'blue'],
            'description' => '<p>' . esc_html($description) . '</p>',
            'actions' => sprintf('<p><a href="%s">%s</a></p>', esc_url(AdminScreen::url()), esc_html__('Open the list of requests', 'legal-intake')),
            'test' => 'legal_intake',
        ];
    }
}
