<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Classes\ConsoleCommands;

use Espo\Core\Console\Command;
use Espo\Core\Console\Command\Params;
use Espo\Core\Console\IO;
use Espo\Modules\Legal\Tools\Automation\Hooks;
use RuntimeException;

/**
 * Tells another service about every new inquiry, without the client's data:
 *   legal:hook list
 *   legal:hook add https://…
 *   legal:hook remove https://…
 */
class Hook implements Command
{
    public function __construct(private Hooks $hooks) {}

    public function run(Params $params, IO $io): void
    {
        $action = $params->getArgument(0);
        $url = (string) $params->getArgument(1);

        if ($action === 'list') {
            array_map($io->writeLine(...), $this->hooks->addresses());

            return;
        }

        if (filter_var($url, FILTER_VALIDATE_URL) === false || !str_starts_with($url, 'https://')) {
            throw new RuntimeException("'$url' is not an address that begins with https://.");
        }

        if ($action === 'add') {
            $key = $this->hooks->add($url);
            $io->writeLine("New inquiries are reported to $url, without the client's name and story.");
            $io->writeLine("They are signed with this key: $key");

            return;
        }

        if ($action !== 'remove') {
            throw new RuntimeException("legal:hook knows list, add and remove, not '$action'.");
        }

        $this->hooks->remove($url);
        $io->writeLine("Nothing is sent to $url any more.");
    }
}
