/*
 * The "Search" panel in the page editor: what a page looks like among the results of a search
 * engine. The description is the page's excerpt, so it is one field in two places.
 */
(() => {
	'use strict';

	const { TextControl, TextareaControl } = wp.components;
	const { useEntityProp } = wp.coreData;
	const { useSelect } = wp.data;
	const { PluginDocumentSettingPanel, store } = wp.editor;
	const { createElement } = wp.element;
	const { key, types, title, searchTitle, searchTitleHelp, description, descriptionHelp } = window.fictioSearch;

	const SearchPanel = () => {
		const type = useSelect((select) => select(store).getCurrentPostType(), []);
		const [meta, setMeta] = useEntityProp('postType', type, 'meta');
		const [excerpt, setExcerpt] = useEntityProp('postType', type, 'excerpt');

		if (!types.includes(type)) {
			return null;
		}

		return createElement(
			PluginDocumentSettingPanel,
			{ name: 'search', title },
			createElement(TextControl, {
				label: searchTitle,
				help: searchTitleHelp,
				value: meta?.[key] ?? '',
				onChange: (value) => setMeta({ ...meta, [key]: value }),
			}),
			createElement(TextareaControl, {
				label: description,
				help: descriptionHelp,
				value: excerpt ?? '',
				onChange: setExcerpt,
			}),
		);
	};

	wp.plugins.registerPlugin('fictio-search', { render: SearchPanel });
})();
