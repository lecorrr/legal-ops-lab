/*
 * Brings n8n to the state this repository describes: the flows, and the keys they use. It runs
 * before every start. n8n needs half a minute to take them in, so they are given to it only when
 * something has changed. Flows that somebody has made in the editor stay.
 */
import { execFileSync } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';

const FLOWS = '/srv/flows';
const WORK = '/tmp/apply';
const APPLIED = '/home/node/.n8n/applied';

const env = process.env;

function secret(name) {
	const value = readFileSync(`/run/secrets/${name}`, 'utf8').trim();

	if (!value) {
		throw new Error(`The secret ${name} is empty.`);
	}

	return value;
}

const keys = [
	{ id: 'crm', name: 'CRM', type: 'httpHeaderAuth', data: { name: 'X-Api-Key', value: secret('automation_api_key') } },
	{ id: 'crm-signature', name: 'Signature of the CRM', type: 'crypto', data: { hmacSecret: secret('automation_hook_key') } },
	{ id: 'telegram', name: 'Telegram bot', type: 'telegramApi', data: { accessToken: secret('telegram_token'), baseUrl: env.TELEGRAM_API } },
	{
		id: 'telegram-updates',
		name: 'Messages to the bot',
		type: 'httpHeaderAuth',
		data: { name: 'X-Telegram-Bot-Api-Secret-Token', value: secret('telegram_updates_key') },
	},
	{ id: 'watch', name: 'Watch', type: 'httpHeaderAuth', data: { name: 'X-Watch-Key', value: secret('watch_key') } },
	{ id: 'audit', name: 'Audit of the website', type: 'httpHeaderAuth', data: { name: 'X-Audit-Key', value: secret('audit_hook_key') } },
	{
		id: 'mail',
		name: 'Mail',
		type: 'smtp',
		data: { host: env.SMTP_HOST, port: 465, secure: true, user: env.MAIL_FROM, password: secret('automation_mail_password') },
	},
];

const flows = readdirSync(FLOWS).sort().map((file) => {
	const flow = JSON.parse(readFileSync(`${FLOWS}/${file}`, 'utf8'));

	for (const node of flow.nodes) {
		if (node.type === 'n8n-nodes-base.scheduleTrigger') {
			node.parameters.rule = { interval: [{ field: 'seconds', secondsInterval: Number(env.ROUND_SECONDS) }] };
		}
	}

	return flow;
});

const wanted = createHash('sha256').update(JSON.stringify([keys, flows])).digest('hex');

// Not in the environment, where every flow could read them. n8n wants the owner's password as a
// hash, and complains at every start about a key that ends with a line break.
const { hashSync } = createRequire('/usr/local/lib/node_modules/n8n/package.json')('bcryptjs');
writeFileSync('/tmp/owner', hashSync(secret('automation_password'), 10), { mode: 0o600 });
writeFileSync('/tmp/key', secret('automation_key'), { mode: 0o600 });
// Nobody learns this one: there are no programs to run in the flows, and so nothing to let in.
writeFileSync('/tmp/runners', randomUUID(), { mode: 0o600 });

if (!existsSync(APPLIED) || readFileSync(APPLIED, 'utf8') !== wanted) {
	const n8n = (...args) => execFileSync('n8n', args, { stdio: 'inherit' });

	mkdirSync(WORK, { recursive: true, mode: 0o700 });
	writeFileSync(`${WORK}/keys.json`, JSON.stringify(keys));
	writeFileSync(`${WORK}/flows.json`, JSON.stringify(flows));

	try {
		n8n('import:credentials', `--input=${WORK}/keys.json`);
		n8n('import:workflow', `--input=${WORK}/flows.json`);
		flows.forEach(({ id }) => n8n('publish:workflow', `--id=${id}`));
	} finally {
		rmSync(WORK, { recursive: true });
	}

	writeFileSync(APPLIED, wanted);
	console.log(`${flows.length} flows are in place`);
}
