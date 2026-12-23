<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\Form;
use LegalIntake\Core\FormToken;
use WP_REST_Request;
use WP_REST_Response;

/** POST /wp-json/legal-intake/v1/submissions, used by the form's script. */
final readonly class RestEndpoint
{
    public const NAMESPACE = 'legal-intake/v1';
    public const ROUTE = '/submissions';

    public function __construct(
        private SubmitHandler $handler,
        private Settings $settings,
    ) {}

    public function register(): void
    {
        register_rest_route(self::NAMESPACE, self::ROUTE, [
            'methods' => 'POST',
            'callback' => $this->submit(...),
            // Anyone may send a request to the firm; the form token and the rate limit guard it.
            'permission_callback' => '__return_true',
        ]);
    }

    private function submit(WP_REST_Request $request): WP_REST_Response
    {
        $input = $request->get_json_params();
        $input = is_array($input) ? $input : [];

        Language::use(($input['language'] ?? '') === 'en' ? 'en' : 'uk');

        $result = $this->handler->handle($input, (string) ($_SERVER['REMOTE_ADDR'] ?? ''));

        if ($result->isAccepted()) {
            return new WP_REST_Response(['message' => Messages::accepted(Form::from($input['form']))], $result->httpStatus);
        }

        return new WP_REST_Response([
            'message' => Messages::failure($result),
            'fields' => (object) array_map(Messages::problem(...), $result->problems),
            'token' => $result->error === SubmitResult::STALE
                ? FormToken::issue(time(), $this->settings->secret())
                : null,
        ], $result->httpStatus);
    }
}
