<?php

/**
 * Title: Page not found
 * Slug: fictio/not-found
 * Inserter: no
 */

declare(strict_types=1);

?>
<!-- wp:group {"tagName":"main","align":"full","className":"page-main","layout":{"type":"constrained","contentSize":"72rem"}} -->
<main class="wp-block-group alignfull page-main"><!-- wp:heading {"level":1} -->
<h1 class="wp-block-heading"><?php echo esc_html__('There is no such page', 'fictio'); ?></h1>
<!-- /wp:heading -->

<!-- wp:paragraph -->
<p><?php echo esc_html__('The address may have changed. Start from the home page or write to us.', 'fictio'); ?></p>
<!-- /wp:paragraph -->

<!-- wp:buttons -->
<div class="wp-block-buttons"><!-- wp:button -->
<div class="wp-block-button"><a class="wp-block-button__link wp-element-button" href="<?php echo esc_url(home_url(get_locale() === 'uk' ? '/' : '/en/')); ?>"><?php echo esc_html__('Home page', 'fictio'); ?></a></div>
<!-- /wp:button --></div>
<!-- /wp:buttons --></main>
<!-- /wp:group -->
