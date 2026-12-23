<?php

// Constants that WordPress and wp-config.php define while they run. Only for the static analysis.

declare(strict_types=1);

define('ABSPATH', '/reference/wordpress/');
define('WPMU_PLUGIN_DIR', '/reference');
define('MINUTE_IN_SECONDS', 60);
define('DAY_IN_SECONDS', 86400);
define('FICTIO_SMTP_HOST', 'smtp.fictio.test');
define('FICTIO_SMTP_PORT', 465);
define('FICTIO_SMTP_PASSWORD', 'secret');
define('FICTIO_MAIL_FROM', 'site@fictio.test');
define('FICTIO_CA_FILE', '/run/secrets/ca.crt');
