<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\Form;

/**
 * Takes a form that the browser posted to its own page because the script did not run. After a
 * success it redirects, so that reloading the page does not send the form again; otherwise the
 * page is shown with the errors and with what the person typed.
 */
final class PagePost
{
    public const SENT_PARAMETER = 'sent';

    /** Fields are sent as "intake[email]": WordPress takes a bare "name" for the name of a page. */
    private const GROUP = 'intake';

    private ?SubmitResult $result = null;

    /** @var array<string, string> */
    private array $input = [];

    public function __construct(private readonly SubmitHandler $handler) {}

    public function receive(): void
    {
        $input = wp_unslash($_POST[self::GROUP] ?? null);

        if (!is_array($input)) {
            return;
        }

        $this->input = array_filter($input, is_string(...));
        $this->result = $this->handler->handle($this->input, (string) ($_SERVER['REMOTE_ADDR'] ?? ''));

        if ($this->result->isAccepted()) {
            $form = $this->input['form'];
            wp_safe_redirect(add_query_arg(self::SENT_PARAMETER, $form) . "#intake-$form", 303);
            exit;
        }

        status_header($this->result->httpStatus);
        nocache_headers();
    }

    public static function inputName(string $field): string
    {
        return self::GROUP . "[$field]";
    }

    public function resultFor(Form $form): ?SubmitResult
    {
        return ($this->input['form'] ?? '') === $form->value ? $this->result : null;
    }

    public function isSent(Form $form): bool
    {
        return ($_GET[self::SENT_PARAMETER] ?? '') === $form->value;
    }

    public function typed(string $name): string
    {
        return $this->input[$name] ?? '';
    }
}
