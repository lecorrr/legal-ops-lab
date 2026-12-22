<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Classes\ConsoleCommands;

use Espo\Core\Console\Command;
use Espo\Core\Console\Command\Params;
use Espo\Core\Console\IO;
use Espo\Modules\Legal\Tools\Setup\Setup as SetupTool;

class Setup implements Command
{
    public function __construct(private SetupTool $setup) {}

    public function run(Params $params, IO $io): void
    {
        $changes = 0;

        foreach ($this->setup->run() as $change) {
            $io->writeLine("  set: $change");
            $changes++;
        }

        $io->writeLine($changes === 0 ? 'The CRM is set up, nothing to change.' : "The CRM is set up, changes: $changes.");
    }
}
