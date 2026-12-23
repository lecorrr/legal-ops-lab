<?php

declare(strict_types=1);

namespace LegalIntake\WordPress;

use DateTimeImmutable;
use LegalIntake\Core\Form;
use LegalIntake\Core\FormToken;
use LegalIntake\Core\Origin;
use LegalIntake\Core\Submission;
use LegalIntake\Core\Uuid;
use LegalIntake\Core\Validator;
use LegalIntake\Core\Vault;

/**
 * What happens to a submitted form, whether the script or the browser itself sent it.
 *
 * Once this returns "accepted", the request is in the database. The visitor never depends on
 * the CRM being up.
 */
final readonly class SubmitHandler
{
    /** Hidden from people; a filled value means a bot. */
    public const TRAP_FIELD = 'website';

    /** Somebody can put a stranger's address into the news form, but not fill their mailbox. */
    private const LETTERS_A_DAY = 3;

    public function __construct(
        private SubmissionTable $table,
        private Delivery $delivery,
        private Vault $vault,
        private RateLimit $rateLimit,
        private Settings $settings,
    ) {}

    /**
     * @param array<mixed> $input
     */
    public function handle(array $input, string $address): SubmitResult
    {
        $form = Form::tryFrom(is_string($input['form'] ?? null) ? $input['form'] : '');
        $token = is_string($input['token'] ?? null) ? FormToken::parse($input['token'], $this->settings->secret()) : null;

        if ($form === null || $token === null || $token->isExpired(time())) {
            return SubmitResult::failed(422, SubmitResult::STALE);
        }

        if ($token->isTooFresh(time())) {
            return SubmitResult::failed(422, SubmitResult::TOO_FAST);
        }

        $checked = Validator::check($form, $input);

        if ($checked->problems !== []) {
            return SubmitResult::invalid($checked->problems);
        }

        if ($this->rateLimit->isExceededBy($address)) {
            return SubmitResult::failed(429, SubmitResult::TOO_MANY);
        }

        $language = ($input['language'] ?? '') === 'en' ? 'en' : 'uk';
        $submission = new Submission(
            form: $form,
            language: $language,
            values: $checked->values,
            origin: Origin::fromInput($input),
            consentVersion: Consent::version($form, $language),
            submittedAt: new DateTimeImmutable(),
        );

        if ($form === Form::News && $this->hasLettersEnough($submission->email())) {
            // Whoever asks does not get to know who is on the list.
            return SubmitResult::accepted();
        }

        $isSpam = ($input[self::TRAP_FIELD] ?? '') !== '';
        $id = $this->store($submission, $token->submissionId(), $isSpam);

        if ($id !== null && !$isSpam) {
            $this->delivery->deliverNow($id);
        }

        return SubmitResult::accepted();
    }

    private function hasLettersEnough(string $email): bool
    {
        $sent = $this->table->countLately(Form::News->value, $this->vault->fingerprint($email), DAY_IN_SECONDS);

        return $sent >= self::LETTERS_A_DAY;
    }

    /**
     * @return ?string The id, or null when the same request is already stored: the visitor
     *     clicked twice or the browser sent the form again.
     */
    private function store(Submission $submission, string $id, bool $isSpam): ?string
    {
        $fingerprint = $submission->fingerprint();

        if ($this->table->hasFingerprint($id, $fingerprint)) {
            return null;
        }

        // The id is taken when somebody went back and sent the same form with another text.
        // That is a new request, not a repeated one.
        foreach ([$id, Uuid::random()] as $candidate) {
            $isAdded = $this->table->add(
                id: $candidate,
                form: $submission->form->value,
                language: $submission->language,
                payload: $this->vault->lock($submission->toCrm($candidate)),
                fingerprint: $fingerprint,
                emailFingerprint: $this->vault->fingerprint($submission->email()),
                status: $isSpam ? SubmissionStatus::Spam : SubmissionStatus::Pending,
            );

            if ($isAdded) {
                return $candidate;
            }
        }

        return null;
    }
}
