<?php

/**
 * Title: Footer
 * Slug: fictio/footer
 * Inserter: no
 */

declare(strict_types=1);

?>
<!-- wp:group {"align":"full","className":"site-footer","backgroundColor":"ink","textColor":"paper","style":{"spacing":{"padding":{"top":"var:preset|spacing|40","bottom":"var:preset|spacing|40"}}},"layout":{"type":"constrained","contentSize":"72rem"}} -->
<div class="wp-block-group alignfull site-footer has-paper-color has-ink-background-color has-text-color has-background" style="padding-top:var(--wp--preset--spacing--40);padding-bottom:var(--wp--preset--spacing--40)"><!-- wp:group {"className":"site-footer__row","layout":{"type":"default"}} -->
<div class="wp-block-group site-footer__row"><!-- wp:paragraph {"className":"site-footer__note"} -->
<p class="site-footer__note"><?php echo esc_html__('Fictio is not a real law firm. The site is a study project: it gives no legal advice and offers no services.', 'fictio'); ?></p>
<!-- /wp:paragraph -->

<!-- wp:navigation {"metadata":{"name":"footer"},"overlayMenu":"never","layout":{"type":"flex","orientation":"vertical"}} /-->

<!-- wp:paragraph -->
<p><a href="mailto:office@fictio.test">office@fictio.test</a><br><?php echo esc_html__('Monday to Friday, 9:00 to 18:00, Kyiv time', 'fictio'); ?></p>
<!-- /wp:paragraph --></div>
<!-- /wp:group --></div>
<!-- /wp:group -->
