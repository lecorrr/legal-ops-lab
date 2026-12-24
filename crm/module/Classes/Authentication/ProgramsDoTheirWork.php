<?php

declare(strict_types=1);

namespace Espo\Modules\Legal\Classes\Authentication;

use Espo\Core\Api\Request;
use Espo\Core\Authentication\AuthenticationData;
use Espo\Core\Authentication\Hook\OnLogin;
use Espo\Core\Authentication\Result;
use Espo\Core\Exceptions\Forbidden;

/**
 * The key of a program does the work of that program and nothing else. A role alone is not
 * enough: EspoCRM shows every user their own history, and the website's names everybody who
 * wrote to the firm.
 */
class ProgramsDoTheirWork implements OnLogin
{
    public const WEBSITE = 'website';
    public const AUTOMATION = 'automation';
    public const ASSISTANT = 'assistant';

    /** The calls, and the parameters each may have in its address. */
    private const WORK = [
        self::WEBSITE => ['POST /Inquiry' => []],
        self::AUTOMATION => [
            // No "q": EspoCRM searches the names of clients even for those who may not read them,
            // and would tell whether somebody has written to the firm.
            'GET /Inquiry' => ['primaryFilter', 'select', 'orderBy', 'maxSize'],
            'POST /News/telegram/readers' => [],
            'DELETE /News/telegram/readers/*' => ['blocked'],
            'POST /News/telegram/batch' => [],
        ],
        self::ASSISTANT => [
            'GET /KnowledgeBaseArticle' => ['primaryFilter', 'select', 'orderBy', 'maxSize'],
        ],
    ];

    public function process(Result $result, AuthenticationData $data, Request $request): void
    {
        $work = self::WORK[$result->getUser()?->getUserName()] ?? null;

        if ($work === null) {
            return;
        }

        $call = "{$request->getMethod()} {$request->getResourcePath()}";
        $parameters = array_keys($request->getQueryParams());

        foreach ($work as $pattern => $allowed) {
            if (fnmatch($pattern, $call, FNM_PATHNAME) && array_diff($parameters, $allowed) === []) {
                return;
            }
        }

        throw new Forbidden("This key may only be used for its program's own work.");
    }
}
