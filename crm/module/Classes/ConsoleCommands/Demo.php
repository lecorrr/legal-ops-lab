<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Classes\ConsoleCommands;

use Espo\Core\Console\Command;
use Espo\Core\Console\Command\Params;
use Espo\Core\Console\IO;
use Espo\Modules\Legal\Tools\Setup\Demo as DemoTool;

class Demo implements Command
{
    public function __construct(private DemoTool $demo) {}

    public function run(Params $params, IO $io): void
    {
        foreach ($this->demo->run() as $record) {
            $io->writeLine("  created: $record");
        }

        $io->writeLine('The demo data is in place.');
    }
}
