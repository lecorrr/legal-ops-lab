<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\Form;

/** The "Request form" block. Its editor controls come from the attributes, without a script. */
final readonly class FormBlock
{
    public const NAME = 'legal-intake/form';

    public function __construct(
        private FormView $view,
        private string $pluginFile,
        private string $version,
    ) {}

    public function register(): void
    {
        wp_register_style('legal-intake', plugins_url('assets/form.css', $this->pluginFile), [], $this->version);
        wp_register_script(
            'legal-intake',
            plugins_url('assets/form.js', $this->pluginFile), // @phpstan-ignore argument.type (never empty)
            [],
            $this->version,
            ['strategy' => 'defer'],
        );

        register_block_type(self::NAME, [
            'api_version' => 3,
            'title' => __('Request form', 'legal-intake'),
            'category' => 'widgets',
            'icon' => 'email',
            'attributes' => [
                'form' => [
                    'type' => 'string',
                    'enum' => array_column(Form::cases(), 'value'),
                    'default' => Form::Request->value,
                    'label' => __('Form', 'legal-intake'),
                ],
                'practice' => [
                    'type' => 'string',
                    'enum' => ['', ...Form::PRACTICES],
                    'default' => '',
                    'label' => __('Practice chosen in advance', 'legal-intake'),
                ],
            ],
            'supports' => ['autoRegister' => true, 'html' => false],
            'style_handles' => ['legal-intake'],
            'view_script_handles' => ['legal-intake'],
            'render_callback' => fn(array $attributes): string => $this->view->render(
                Form::tryFrom((string) $attributes['form']) ?? Form::Request,
                ['practice' => (string) $attributes['practice']],
            ),
        ]);
    }
}
