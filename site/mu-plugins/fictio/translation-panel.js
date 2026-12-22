/*
 * The "Translation" panel in the page editor. A page and its version in the other language are
 * a pair when both have the same key.
 */
(() => {
	'use strict';

	const { TextControl } = wp.components;
	const { useEntityProp } = wp.coreData;
	const { useSelect } = wp.data;
	const { PluginDocumentSettingPanel, store } = wp.editor;
	const { createElement } = wp.element;
	const { key, types, title, label, help } = window.fictioTranslation;

	const TranslationPanel = () => {
		const type = useSelect((select) => select(store).getCurrentPostType(), []);
		const [meta, setMeta] = useEntityProp('postType', type, 'meta');

		if (!types.includes(type)) {
			return null;
		}

		return createElement(
			PluginDocumentSettingPanel,
			{ name: 'translation', title },
			createElement(TextControl, {
				label,
				help,
				value: meta?.[key] ?? '',
				onChange: (value) => setMeta({ ...meta, [key]: value }),
			}),
		);
	};

	wp.plugins.registerPlugin('fictio-translation', { render: TranslationPanel });
})();
