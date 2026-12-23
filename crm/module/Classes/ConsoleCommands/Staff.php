<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Classes\ConsoleCommands;

use Espo\Core\Console\Command;
use Espo\Core\Console\Command\Params;
use Espo\Core\Console\IO;
use Espo\Modules\Legal\Tools\Staff\Accounts;
use RuntimeException;

/**
 * For the program in staff/, which talks JSON:
 *   legal:staff list
 *   legal:staff save     {"login": …, "name": …, "email": …, "role": …, "practices": […]}
 *   legal:staff close    {"login": …, "successor": …}
 *   legal:staff invite   {"login": …}
 */
class Staff implements Command
{
    public function __construct(private Accounts $accounts) {}

    public function run(Params $params, IO $io): void
    {
        $action = $params->getArgument(0);
        $data = $action === 'list' ? [] : json_decode($io->readLine(), true, flags: JSON_THROW_ON_ERROR);

        $result = match ($action) {
            'list' => $this->accounts->list(),
            'save' => $this->accounts->save($data['login'], $data['name'], $data['email'], $data['role'], $data['practices']),
            'close' => $this->accounts->close($data['login'], $data['successor']),
            'invite' => $this->accounts->invite($data['login']),
            default => throw new RuntimeException("legal:staff knows list, save, close and invite, not '$action'."),
        };

        $io->writeLine(json_encode($result, JSON_UNESCAPED_UNICODE | JSON_THROW_ON_ERROR));
    }
}
