<?php

declare(strict_types=1);

namespace Fictio;

use PHPMailer\PHPMailer\PHPMailer;

/** All mail of the site goes through the firm's mail server, where the site has its own account. */
final class Mail
{
    public static function register(): void
    {
        add_filter('wp_mail_from', static fn(): string => FICTIO_MAIL_FROM);
        add_filter('wp_mail_from_name', static fn(): string => get_bloginfo('name'));
        add_action('phpmailer_init', static function (PHPMailer $mailer): void {
            $mailer->isSMTP();
            $mailer->Host = FICTIO_SMTP_HOST;
            $mailer->Port = FICTIO_SMTP_PORT;
            $mailer->SMTPSecure = PHPMailer::ENCRYPTION_SMTPS;
            $mailer->SMTPOptions = ['ssl' => ['cafile' => FICTIO_CA_FILE]];
            $mailer->SMTPAuth = true;
            $mailer->Username = FICTIO_MAIL_FROM;
            $mailer->Password = FICTIO_SMTP_PASSWORD;
            $mailer->Timeout = 10;
        });
        add_action('wp_mail_failed', static function (\WP_Error $error): void {
            error_log('Mail was not sent: ' . $error->get_error_message());
        });
    }
}
