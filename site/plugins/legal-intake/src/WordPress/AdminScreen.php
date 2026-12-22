<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use LegalIntake\Core\Form;
use LegalIntake\Core\Vault;
use RuntimeException;

/**
 * "Requests" in the admin area: whether each request reached the CRM. People read requests in
 * the CRM, so this list shows no personal data; only for suspected spam it shows the text,
 * because somebody has to decide.
 */
final readonly class AdminScreen
{
    private const SLUG = 'legal-intake';
    private const CAPABILITY = 'manage_options';
    private const ACTION = 'legal_intake_send';
    private const PAGE_SIZE = 50;

    public function __construct(
        private SubmissionTable $table,
        private Delivery $delivery,
        private Vault $vault,
    ) {}

    public static function url(): string
    {
        return admin_url('admin.php?page=' . self::SLUG);
    }

    public function register(): void
    {
        add_menu_page(
            __('Requests', 'legal-intake'),
            __('Requests', 'legal-intake'),
            self::CAPABILITY,
            self::SLUG,
            $this->render(...),
            'dashicons-email',
            26,
        );
    }

    /** Handles the "Send to the CRM" button. */
    public function send(): void
    {
        $id = sanitize_text_field(wp_unslash((string) ($_POST['id'] ?? '')));

        if (!current_user_can(self::CAPABILITY)) {
            wp_die(esc_html__('You may not do this.', 'legal-intake'), 403);
        }

        check_admin_referer(self::ACTION . $id);

        if ($this->table->requeue($id)) {
            $this->delivery->deliverNow($id);
        }

        wp_safe_redirect(self::url());
        exit;
    }

    public static function actionName(): string
    {
        return 'admin_post_' . self::ACTION;
    }

    private function render(): void
    {
        $page = max(1, (int) ($_GET['paged'] ?? 1));
        $counts = $this->table->countByStatus();
        $submissions = $this->table->page($page, self::PAGE_SIZE);

        echo '<div class="wrap"><h1>' . esc_html__('Requests', 'legal-intake') . '</h1>';
        echo '<p>' . esc_html(sprintf(
            /* translators: 1-4: numbers of requests */
            __('Delivered: %1$d. Waiting: %2$d. Refused by the CRM: %3$d. Spam: %4$d.', 'legal-intake'),
            $counts[SubmissionStatus::Delivered->value],
            $counts[SubmissionStatus::Pending->value],
            $counts[SubmissionStatus::Refused->value],
            $counts[SubmissionStatus::Spam->value],
        )) . '</p>';
        echo '<table class="widefat striped"><thead><tr>';

        foreach ([
            __('Received', 'legal-intake'),
            __('Form', 'legal-intake'),
            __('Status', 'legal-intake'),
            __('Attempts', 'legal-intake'),
            __('Details', 'legal-intake'),
            '',
        ] as $heading) {
            echo '<th scope="col">' . esc_html($heading) . '</th>';
        }

        echo '</tr></thead><tbody>';

        foreach ($submissions as $submission) {
            $this->renderRow($submission);
        }

        if ($submissions === []) {
            echo '<tr><td colspan="6">' . esc_html__('No requests yet. They appear here as soon as somebody sends a form.', 'legal-intake') . '</td></tr>';
        }

        echo '</tbody></table>';
        echo wp_kses_post((string) paginate_links([
            'base' => self::url() . '&paged=%#%',
            'format' => '',
            'current' => $page,
            'total' => (int) ceil(array_sum($counts) / self::PAGE_SIZE),
        ]));
        echo '</div>';
    }

    private function renderRow(StoredSubmission $submission): void
    {
        $status = match ($submission->status) {
            SubmissionStatus::Pending => __('Waiting for the CRM', 'legal-intake'),
            SubmissionStatus::Delivered => __('In the CRM', 'legal-intake'),
            SubmissionStatus::Refused => __('Refused by the CRM', 'legal-intake'),
            SubmissionStatus::Spam => __('Looks like spam', 'legal-intake'),
        };

        $form = Form::tryFrom($submission->form);

        printf(
            '<tr><td>%s</td><td>%s (%s)</td><td><strong>%s</strong></td><td>%d</td><td>%s</td><td>%s</td></tr>',
            esc_html(get_date_from_gmt($submission->createdAt, 'd.m.Y H:i')),
            esc_html($form === null ? $submission->form : Labels::form($form)),
            esc_html($submission->language),
            esc_html($status),
            (int) $submission->attempts,
            esc_html($this->details($submission)),
            $submission->status === SubmissionStatus::Delivered ? '' : $this->button($submission->id), // phpcs:ignore -- escaped in button()
        );
    }

    private function details(StoredSubmission $submission): string
    {
        if ($submission->status !== SubmissionStatus::Spam) {
            return $submission->lastError;
        }

        try {
            $inquiry = $this->vault->unlock($submission->payload);
        } catch (RuntimeException $e) {
            return $e->getMessage();
        }

        return wp_trim_words(implode(': ', array_filter([$inquiry['name'] ?? '', $inquiry['message'] ?? ''])), 30);
    }

    private function button(string $id): string
    {
        return sprintf(
            '<form method="post" action="%s"><input type="hidden" name="action" value="%s"><input type="hidden" name="id" value="%s">%s<button class="button">%s</button></form>',
            esc_url(admin_url('admin-post.php')),
            esc_attr(self::ACTION),
            esc_attr($id),
            wp_nonce_field(self::ACTION . $id, '_wpnonce', true, false),
            esc_html__('Send to the CRM', 'legal-intake'),
        );
    }
}
