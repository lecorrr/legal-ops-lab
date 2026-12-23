# Те саме в Make і Zapier

Коли надходить звернення, CRM повідомляє про нього n8n, а той пише в групу офісу в Telegram. Make і
Zapier можуть отримувати те саме повідомлення. Тут описано, як зібрати такий сценарій у кожному з них.

## Що вибрати

| | n8n | Make | Zapier |
|---|---|---|---|
| Де працює | на сервері фірми | у хмарі Make | у хмарі Zapier |
| Скільки коштує | нічого, крім місця на сервері | до 1000 кредитів на місяць безкоштовно, два активні сценарії | вебхуки лише з платним тарифом |
| Хто доглядає | фірма: оновлення, копії | Make | Zapier |
| Для чого брати | для всього, що торкається клієнтів | щоб з'єднати кілька сервісів без сервера | коли потрібного сервісу немає в інших |

Ціни подано станом на грудень 2026: [Make](https://www.make.com/en/pricing),
[Zapier](https://zapier.com/pricing).

Юридична фірма відповідає за таємницю, тому за межі фірми виходить лише те, що не скаже чужому
нічого: номер звернення, практика, строк, хто відповідає й посилання, яке відкриється тільки
співробітникові. Імені, адреси й тексту в повідомленні немає. Їх не бачить і ключ, від імені якого
CRM надсилає повідомлення, тож помилкою в сценарії цього не зміниш.

```json
[{"id": "998b38a577a86084d", "number": "R-00005", "status": "New",
  "responseDueAt": "2026-12-24 11:00:00",
  "practiceAreaName": "\u0422\u043e\u0440\u0433\u043e\u0432\u0456 \u043c\u0430\u0440\u043a\u0438",
  "assignedUserName": "\u041e\u0441\u0442\u0430\u043f"}]
```

Це завжди список, бо звернень може бути кілька. Час у ньому всесвітній (UTC).

## Бот

Обидва сценарії пишуть через бота. Створіть окремого, для проби: у Telegram напишіть
[@BotFather](https://t.me/BotFather) команду `/newbot`, збережіть ключ, додайте бота до групи.
Напишіть у групі `/start`, і адреса `https://api.telegram.org/botКЛЮЧ/getUpdates` покаже її номер: це
`chat.id`, від'ємне число.

## Make

1. Новий сценарій, перший модуль «Webhooks», «Custom webhook», «Add».
2. У розширених налаштуваннях вебхука (Advanced settings) увімкніть «Get request headers» і
   «JSON pass-through». Без них підпис не перевірити: він рахується з тексту, який надійшов.
3. Скопіюйте адресу й повідомте її CRM. У відповідь надрукується ключ підпису:

```bash
make connect URL=https://hook.eu1.make.com/…
```

4. Натисніть «Run once» і надішліть звернення з сайту. CRM передасть його за дві хвилини, і Make
   покаже, що прийшло: `value` і `Headers`.
5. Другий модуль «JSON», «Parse JSON», поле `value` з першого. Далі список розпадеться на окремі
   звернення сам.
6. Між ними фільтр «Підпис правильний», умова «Text operators: Ends with»:

```
{{toString(toBinary(get(map(1.`__IMTHEADERS__`; "value"; "name"; "signature"); 1); "base64"))}}
```

```
{{sha256(1.value; "hex"; "КЛЮЧ З КРОКУ 3"; "text")}}
```

   У заголовку `Signature` закодовано номер вебхука й підпис, тому рядок має закінчуватися підписом.

7. Третій модуль «Telegram Bot», «Send a Text Message or a Reply». Текст:

```
Нове звернення {{2.number}}
{{2.practiceAreaName}}
Відповідає {{2.assignedUserName}}, до {{formatDate(parseDate(2.responseDueAt; "YYYY-MM-DD HH:mm:ss"; "UTC"); "DD.MM, HH:mm"; "Europe/Kyiv")}}
https://crm.fictio.test:7443/#Inquiry/view/{{2.id}}
```

8. Увімкніть сценарій, розклад «Immediately as data arrives».

## Zapier

1. Новий Zap, тригер «Webhooks by Zapier», подія «Catch Raw Hook». Саме Raw: звичайний Catch Hook
   розбирає текст, і підпис уже не зійдеться.
2. Скопіюйте адресу й повідомте її CRM:

```bash
make connect URL=https://hooks.zapier.com/hooks/catch/…
```

3. Надішліть звернення з сайту й натисніть «Test trigger» за дві хвилини.
4. Крок «Code by Zapier», «Run Javascript». У «Input Data» три поля: `body` (Raw Body), `signature`
   (заголовок Signature) і `key` (ключ, який надрукував `make connect`):

```js
const { createHmac } = require('crypto');

const [, received] = Buffer.from(inputData.signature || '', 'base64').toString().split(':');
const expected = createHmac('sha256', inputData.key).update(inputData.body).digest('hex');
const isGenuine = received === expected;
const kyiv = { timeZone: 'Europe/Kyiv', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' };

output = isGenuine
  ? JSON.parse(inputData.body).map((inquiry) => ({
      ...inquiry,
      isGenuine,
      due: new Date(`${inquiry.responseDueAt.replace(' ', 'T')}Z`).toLocaleString('uk-UA', kyiv),
    }))
  : [{ isGenuine }];
```

5. Крок «Filter by Zapier»: `isGenuine` «Is true».
6. Крок «Telegram», «Send Message», текст з полів `number`, `practiceAreaName`, `assignedUserName`,
   `due` і посиланням `https://crm.fictio.test:7443/#Inquiry/view/` та `id`.
7. Опублікуйте Zap.

## Перевірити

- Звернення з сайту за дві хвилини з'являється в групі двічі: від n8n і від вашого сценарію.
- Чуже не проходить. Надішліть на адресу вебхука що завгодно без підпису:

```bash
curl --json '[{"number": "R-1"}]' https://hook.eu1.make.com/…
```

  У Make сценарій зупиниться на фільтрі, у Zapier Zap покаже «Filtered».

- Якщо сервіс якийсь час не відповідав, CRM повторює спробу протягом шести годин.

## Прибрати

```bash
make connect
```

показує, кому CRM повідомляє про звернення, а

```bash
make disconnect URL=https://hook.eu1.make.com/…
```

прибирає адресу зі списку. Приберіть її й тоді, коли видаляєте сценарій: інакше дані й далі
йтимуть туди, де на них ніхто не чекає.
