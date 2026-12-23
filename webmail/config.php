<?php

/** Roundcube reads this after its own configuration. */

declare(strict_types=1);

$tls = ['ssl' => ['cafile' => '/run/secrets/ca.crt', 'verify_peer' => true, 'verify_peer_name' => true]];

$config['imap_host'] = 'tls://imap.fictio.test:10143';
// Dovecot learns the visitor's address and slows down whoever guesses passwords. Roundcube's own
// limit counts per mailbox, so a stranger could lock a lawyer out with it.
$config['imap_conn_options'] = $tls + ['proxy_protocol' => 2];
$config['login_rate_limit'] = 0;
$config['smtp_host'] = 'ssl://smtp.fictio.test:465';
$config['smtp_conn_options'] = $tls;
$config['username_domain'] = 'fictio.test';

$config['product_name'] = 'Fictio';
$config['support_url'] = '';
$config['language'] = 'uk_UA';
$config['timezone'] = 'Europe/Kyiv';
$config['date_format'] = 'd.m.Y';
$config['time_format'] = 'H:i';
$config['date_long'] = 'd.m.Y H:i';

// Sessions hold the password of the mailbox, encrypted with this key.
$config['cipher_method'] = 'AES-256-CBC';
$config['des_key'] = substr((string) file_get_contents('/run/secrets/webmail_key'), 0, 32);

// The edge ends TLS and says who the visitor is. Nobody else is believed.
$config['use_https'] = true;
$config['proxy_whitelist'] = [getenv('EDGE_ADDRESS')];

// Pictures from elsewhere tell a sender when a message was opened, so nobody gets them unasked.
$config['show_images'] = 0;
$config['enable_spellcheck'] = false;
