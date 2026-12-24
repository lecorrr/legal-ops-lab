<?php

declare(strict_types=1);

namespace LegalOpsLab\Tests\Crm;

use Espo\Modules\Legal\Domain\Instruction;
use InvalidArgumentException;
use PHPUnit\Framework\TestCase;

final class InstructionTest extends TestCase
{
    private const TITLES = ['poshta' => 'Пошта: як читати й писати'];

    public function testTheTitleIsNotRepeatedInTheText(): void
    {
        $instruction = new Instruction('pershyi-den', "# Перший день\n\nДля нового колеги.\n\n## Пошта\n\nУвійдіть.\n");

        self::assertSame('kbpershyiden', $instruction->id());
        self::assertSame('Перший день', $instruction->title());
        self::assertSame("Для нового колеги.\n\n## Пошта\n\nУвійдіть.", $instruction->body('https://crm.fictio.test', []));
    }

    public function testLinksLeadToTheOtherArticles(): void
    {
        $instruction = new Instruction('pershyi-den', "# Перший день\n\nДалі: [poshta.md](poshta.md).");

        self::assertSame(
            'Далі: [Пошта: як читати й писати](#KnowledgeBaseArticle/view/kbposhta).',
            $instruction->body('https://crm.fictio.test', self::TITLES),
        );
        $this->expectException(InvalidArgumentException::class);
        $instruction->body('https://crm.fictio.test', []);
    }

    /** @dataProvider servers */
    public function testAddressesHaveThePortOfThisServer(string $crmUrl, string $mail): void
    {
        $instruction = new Instruction('poshta', "# Пошта\n\nВідкрийте `https://mail.fictio.test:7443`.");

        self::assertSame("Відкрийте $mail.", $instruction->body($crmUrl, []));
    }

    public function testAParagraphIsOneLineAndTheRestStaysAsItIs(): void
    {
        $written = "# Пошта\n\nДля всіх,\nхто пише.\n\n1. Перше,\n   що робити.\n2. Друге.\n\n"
            . "- одне\n- друге,\n  довге\n\n**Важливо.** Так.\n**І це.**\n\n| Що | Де |\n|---|---|\n| А | Б |\n\n## Далі\n\nТекст.";

        self::assertSame(
            "Для всіх, хто пише.\n\n1. Перше, що робити.\n2. Друге.\n\n"
                . "- одне\n- друге, довге\n\n**Важливо.** Так. **І це.**\n\n| Що | Де |\n|---|---|\n| А | Б |\n\n## Далі\n\nТекст.",
            (new Instruction('poshta', $written))->body('https://crm.fictio.test', []),
        );
    }

    public function servers(): iterable
    {
        yield 'the lab' => ['https://crm.fictio.test:7443', 'https://mail.fictio.test:7443'];
        yield 'the lab of the tests' => ['https://crm.fictio.test:7444', 'https://mail.fictio.test:7444'];
        yield 'a real server' => ['https://crm.fictio.test', 'https://mail.fictio.test'];
    }

    public function testEveryInstructionOfTheFirmCanBeAnArticle(): void
    {
        $root = __DIR__ . '/../../..';
        $names = json_decode((string) file_get_contents("$root/crm/module/Resources/setup/instructions.json"), true);
        $titles = [];

        foreach ($names as $name) {
            $titles[$name] = (new Instruction($name, (string) file_get_contents("$root/docs/uk/$name.md")))->title();
        }

        foreach ($names as $name) {
            $instruction = new Instruction($name, (string) file_get_contents("$root/docs/uk/$name.md"));

            self::assertLessThanOrEqual(17, strlen($instruction->id()));
            self::assertStringNotContainsString('.md)', $instruction->body('https://crm.fictio.test', $titles));
        }
    }
}
