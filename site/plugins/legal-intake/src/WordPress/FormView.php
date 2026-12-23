<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\Field;
use LegalIntake\Core\FieldType;
use LegalIntake\Core\Form;
use LegalIntake\Core\FormToken;

/** Draws a form. It works without the script; the script only spares the page reload. */
final readonly class FormView
{
    public function __construct(
        private PagePost $post,
        private Settings $settings,
    ) {}

    /**
     * @param array<string, string> $defaults Values for a form nobody has filled in yet.
     */
    public function render(Form $form, array $defaults = []): string
    {
        $id = "intake-{$form->value}";

        if ($this->post->isSent($form)) {
            return sprintf('<div class="intake" id="%s"><p class="intake__done" role="status">%s</p></div>', $id, esc_html(Messages::accepted($form)));
        }

        $result = $this->post->resultFor($form);
        $fields = array_map(fn(Field $field): string => $this->field($form, $field, $result, $defaults[$field->name] ?? ''), $form->fields());
        $error = $result === null ? '' : Messages::failure($result);

        return sprintf(
            '<div class="intake" id="%1$s"><form method="post" action="%2$s" novalidate data-intake="%3$s" data-failed="%9$s">
                <p class="intake__error" role="alert" tabindex="-1"%4$s>%5$s</p>
                %6$s
                %7$s
                <button class="intake__submit wp-element-button" type="submit">%8$s</button>
            </form>%10$s</div>',
            $id,
            esc_url(remove_query_arg(PagePost::SENT_PARAMETER) . "#$id"),
            esc_url(rest_url(RestEndpoint::NAMESPACE . RestEndpoint::ROUTE)),
            $error === '' ? ' hidden' : '',
            esc_html($error),
            implode("\n", $fields),
            $this->hidden($form, $result),
            esc_html(Labels::button($form)),
            esc_attr(Messages::noConnection()),
            $form === Form::News ? $this->telegram() : '',
        );
    }

    /** The news also come by a bot, to which nobody has to give an address. */
    private function telegram(): string
    {
        return $this->settings->telegramUrl === '' ? '' : sprintf(
            '<p class="intake__other">%s <a href="%s">%s</a></p>',
            esc_html__('Or', 'legal-intake'),
            esc_url(add_query_arg('start', 'news', $this->settings->telegramUrl)),
            esc_html__('get the news in Telegram', 'legal-intake'),
        );
    }

    private function field(Form $form, Field $field, ?SubmitResult $result, string $default): string
    {
        $value = $result === null ? $default : $this->post->typed($field->name);
        $id = "intake-{$form->value}-{$field->name}";
        $problem = $result?->problems[$field->name] ?? null;
        $hint = Labels::hint($field);
        $describedBy = implode(' ', array_filter([$hint === '' ? '' : "$id-hint", "$id-error"]));
        $attributes = sprintf(
            'id="%s" name="%s" aria-describedby="%s"%s%s',
            esc_attr($id),
            esc_attr(PagePost::inputName($field->name)),
            esc_attr($describedBy),
            $field->isRequired ? ' required' : '',
            $problem === null ? '' : ' aria-invalid="true"',
        );
        $error = sprintf(
            '<span class="intake__problem" id="%s-error"%s>%s</span>',
            esc_attr($id),
            $problem === null ? ' hidden' : '',
            $problem === null ? '' : esc_html(Messages::problem($problem)),
        );

        if ($field->type === FieldType::Consent) {
            return sprintf(
                '<div class="intake__field intake__field--consent"><label><input type="checkbox" value="yes" %s%s> <span>%s</span></label>%s</div>',
                $attributes,
                checked($value, 'yes', false),
                $this->consent($form),
                $error,
            );
        }

        return sprintf(
            '<div class="intake__field intake__field--%1$s"><label for="%2$s">%3$s%4$s</label>%5$s%6$s%7$s</div>',
            esc_attr(str_replace('_', '-', $field->name)),
            esc_attr($id),
            esc_html(Labels::field($field)),
            $field->isRequired ? '' : ' <span class="intake__optional">' . esc_html__('optional', 'legal-intake') . '</span>',
            $this->control($field, $attributes, $value),
            $hint === '' ? '' : sprintf('<span class="intake__hint" id="%s-hint">%s</span>', esc_attr($id), esc_html($hint)),
            $error,
        );
    }

    private function control(Field $field, string $attributes, string $value): string
    {
        if ($field->type === FieldType::LongText) {
            return sprintf('<textarea %s rows="6" maxlength="%d">%s</textarea>', $attributes, $field->maxLength, esc_textarea($value));
        }

        if ($field->type === FieldType::Choice) {
            $options = array_map(
                static fn(string $choice): string => sprintf(
                    '<option value="%s"%s>%s</option>',
                    esc_attr($choice),
                    selected($value, $choice, false),
                    esc_html(Labels::choice($choice)),
                ),
                $field->choices,
            );

            return sprintf('<select %s><option value="">%s</option>%s</select>', $attributes, esc_html__('Choose', 'legal-intake'), implode('', $options));
        }

        [$type, $autocomplete] = match (true) {
            $field->type === FieldType::Email => ['email', 'email'],
            $field->type === FieldType::Phone => ['tel', 'tel'],
            $field->name === 'name' => ['text', 'name'],
            $field->name === 'company' => ['text', 'organization'],
            default => ['text', 'off'],
        };

        return sprintf(
            '<input type="%s" autocomplete="%s" maxlength="%d" value="%s" %s>',
            $type,
            $autocomplete,
            $field->maxLength,
            esc_attr($value),
            $attributes,
        );
    }

    /** What the visitor does not fill in, and the trap for bots. */
    private function hidden(Form $form, ?SubmitResult $result): string
    {
        $needsNewToken = $result === null || $result->error === SubmitResult::STALE;
        $values = [
            'form' => $form->value,
            'language' => Language::current(),
            'token' => $needsNewToken ? FormToken::issue(time(), $this->settings->secret()) : $this->post->typed('token'),
            'page' => home_url(add_query_arg([])),
            'referrer' => (string) wp_get_raw_referer(),
            'utm_source' => self::query('utm_source'),
            'utm_medium' => self::query('utm_medium'),
            'utm_campaign' => self::query('utm_campaign'),
        ];
        $inputs = '';

        foreach ($values as $name => $value) {
            $inputs .= sprintf('<input type="hidden" name="%s" value="%s">', esc_attr(PagePost::inputName($name)), esc_attr($value));
        }

        return $inputs . sprintf(
            '<div class="intake__trap" aria-hidden="true"><label>%s <input type="text" name="%s" tabindex="-1" autocomplete="off"></label></div>',
            esc_html__('Leave this empty', 'legal-intake'),
            esc_attr(PagePost::inputName(SubmitHandler::TRAP_FIELD)),
        );
    }

    private static function query(string $name): string
    {
        $value = wp_unslash($_GET[$name] ?? '');

        return is_string($value) ? $value : '';
    }

    private function consent(Form $form): string
    {
        $policy = get_privacy_policy_url();
        $link = $policy === '' ? '' : sprintf(
            ' <a href="%s">%s</a>',
            esc_url($policy),
            esc_html__('How we handle personal data', 'legal-intake'),
        );

        return esc_html(Consent::text($form)) . $link;
    }
}
