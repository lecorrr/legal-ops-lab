/*
 * Sends the request form without leaving the page. If this script does not run, the browser
 * posts the form itself and the server answers with a page.
 */
(() => {
	'use strict';

	/** "email" of a control named "intake[email]". */
	const fieldOf = (name) => name.slice('intake['.length, -1);

	const valuesOf = (form) =>
		Object.fromEntries([...new FormData(form)].map(([name, value]) => [fieldOf(name), value]));

	const showProblem = (control, message) => {
		const place = document.getElementById(`${control.id}-error`);

		if (!place) {
			return;
		}

		place.textContent = message;
		place.hidden = message === '';

		if (message === '') {
			control.removeAttribute('aria-invalid');
		} else {
			control.setAttribute('aria-invalid', 'true');
		}
	};

	const showProblems = (form, message, fields) => {
		const summary = form.querySelector('.intake__error');
		const wrong = [...form.elements].filter((control) => fieldOf(control.name) in fields);

		wrong.forEach((control) => showProblem(control, fields[fieldOf(control.name)]));
		summary.textContent = message;
		summary.hidden = false;
		(wrong[0] ?? summary).focus();
	};

	const showDone = (form, message) => {
		const done = document.createElement('p');

		done.className = 'intake__done';
		done.tabIndex = -1;
		done.setAttribute('role', 'status');
		done.textContent = message;
		form.replaceWith(done);
		done.focus();
	};

	const send = async (form) => {
		const button = form.querySelector('.intake__submit');

		[...form.elements].forEach((control) => showProblem(control, ''));
		form.querySelector('.intake__error').hidden = true;
		button.disabled = true;

		try {
			const response = await fetch(form.dataset.intake, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify(valuesOf(form)),
			});
			const answer = await response.json();

			if (response.ok) {
				showDone(form, answer.message);
				return;
			}

			if (answer.token) {
				form.elements.namedItem('intake[token]').value = answer.token;
			}

			showProblems(form, answer.message, answer.fields ?? {});
		} catch {
			// No connection, or an answer that is not ours, such as a proxy's error page.
			showProblems(form, form.dataset.failed, {});
		} finally {
			button.disabled = false;
		}
	};

	document.addEventListener('submit', (event) => {
		if (event.target.matches('form[data-intake]')) {
			event.preventDefault();
			send(event.target);
		}
	});
})();
