/*
 * The page where a colleague chooses a password. EspoCRM 10.1 draws it again as soon as the first
 * box is left, because its note of a generated password changes from undefined to null. The second
 * box then loses the cursor and what was typed. With null from the start, the page stays as it is.
 */
require('views/user/password-change-request', (PasswordPage) => {
	const { setup } = PasswordPage.prototype;

	PasswordPage.prototype.setup = function () {
		setup.call(this);
		this.model.set('passwordPreview', null, { silent: true });
	};
});
