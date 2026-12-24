<?php

declare(strict_types=1);

require_once __DIR__ . '/../../site/plugins/legal-intake/autoload.php';
require_once __DIR__ . '/../../site/mu-plugins/fictio/Slugs.php';
require_once __DIR__ . '/../../site/mu-plugins/fictio/Redirects.php';

spl_autoload_register(static function (string $class): void {
    $prefix = 'Espo\\Modules\\Legal\\Domain\\';

    if (str_starts_with($class, $prefix)) {
        require __DIR__ . '/../../crm/module/Domain/' . substr($class, strlen($prefix)) . '.php';
    }
});
