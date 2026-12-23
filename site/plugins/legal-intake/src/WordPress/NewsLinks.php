<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\NewsLink;
use LegalIntake\Core\Outcome;
use LegalIntake\Core\Uuid;
use LegalIntake\Core\Vault;

/**
 * What the links in the letters of the news open: a page that asks, with a button that does it.
 * Filters open every link before the reader does, and would confirm or leave in their place.
 *
 * It goes through the queue like the forms. Whoever wants to leave does not have to come back
 * because the CRM was down.
 */
final readonly class NewsLinks
{
    /** The parameter of the page with the link, and the name of the fields of its button. */
    private const NAME = 'news';

    /** The addresses that EspoCRM writes into its letters. */
    private const ENTRY_POINTS = ['confirmOptIn' => NewsLink::Confirm, 'unsubscribe' => NewsLink::Leave];

    public function __construct(
        private SubmissionTable $table,
        private Delivery $delivery,
        private Vault $vault,
        private Settings $settings,
    ) {}

    public function receive(): void
    {
        $opened = self::ENTRY_POINTS[self::text($_GET, 'entryPoint')] ?? null;

        if ($opened !== null) {
            $this->show($opened, self::text($_GET, 'id'));
        }

        $input = is_array($_POST[self::NAME] ?? null) ? $_POST[self::NAME] : [];
        $pressed = NewsLink::tryFrom(self::text($input, 'link'));

        if ($pressed !== null) {
            $id = self::text($input, 'id');
            $this->show($pressed, $id, $this->carryOut($pressed, $id));
        }
    }

    /** Null when nobody came here by a link. */
    public function render(): ?string
    {
        $link = NewsLink::tryFrom(self::text($_GET, self::NAME));

        if ($link === null) {
            return null;
        }

        $result = Outcome::tryFrom(self::text($_GET, 'result'));
        $next = match (true) {
            $result === null => $link,
            $link === NewsLink::Leave && $result === Outcome::Delivered => NewsLink::Return,
            default => null,
        };

        return sprintf(
            '<div class="intake"><p%s>%s</p>%s</div>',
            $result === null ? '' : ' class="intake__done" role="status"',
            esc_html(Messages::news($link, $result)),
            $next === null ? '' : $this->button($next, self::text($_GET, 'id')),
        );
    }

    private function carryOut(NewsLink $link, string $id): Outcome
    {
        if (preg_match('/^[0-9a-z]{10,40}$/', $id) !== 1) {
            return Outcome::Gone;
        }

        $entry = Uuid::random();
        $this->table->add(
            id: $entry,
            form: $link->value,
            language: Language::current(),
            payload: $this->vault->lock(['id' => $id]),
            fingerprint: hash('sha256', "{$link->value} $id"),
            emailFingerprint: $this->vault->fingerprint(''),
            status: SubmissionStatus::Pending,
        );

        return $this->delivery->deliverNow($entry) ?? Outcome::Retry;
    }

    private function show(NewsLink $link, string $id, ?Outcome $result = null): never
    {
        $parameters = array_filter([self::NAME => $link->value, 'id' => $id, 'result' => $result->value ?? '']);

        wp_safe_redirect(add_query_arg(urlencode_deep($parameters), home_url($this->settings->newsPage)), 303);
        exit;
    }

    private function button(NewsLink $link, string $id): string
    {
        return sprintf(
            '<form method="post" action="%1$s"><input type="hidden" name="%2$s[link]" value="%3$s"><input type="hidden" name="%2$s[id]" value="%4$s"><button class="intake__submit wp-element-button">%5$s</button></form>',
            esc_url(home_url($this->settings->newsPage)),
            self::NAME,
            esc_attr($link->value),
            esc_attr($id),
            esc_html(Labels::newsLink($link)),
        );
    }

    /**
     * @param array<mixed> $input
     */
    private static function text(array $input, string $name): string
    {
        $value = wp_unslash($input[$name] ?? '');

        return is_string($value) ? $value : '';
    }
}
