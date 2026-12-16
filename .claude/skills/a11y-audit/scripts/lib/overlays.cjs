// Accessibility overlays (toolbars/widgets that patch a page at runtime). The harness blocks their scripts on
// every state, so the audit grades the site itself; one state marked {overlay: true} keeps the overlay to document
// what it changes and whether its own toolbar is accessible. Extend the list when a new vendor turns up.
module.exports = [
  /userway\.org/i, /acsbapp\.com|accessibe\.com/i, /audioeye\.com/i, /equalweb\.com|nagishli/i, /maxaccess\.io|accessibilityadapter\.com/i,
  /recite\.me|reciteme\.com/i, /eye-able(-cdn)?\.com|eye-able\.io/i, /allyable\.com/i, /enable\.co\.il/i, /accessiblyapp\.com/i,
  /purple-lens|purplelens/i, /adally\.com/i, /accessibilitywidget|accessibility-widget/i, /wp-accessibility-helper|onetap|pojo-accessibility/i,
  /cdn\.elementor\.com\/a11y\//i,   // Elementor Ally widget ; its WP plugin is pojo-accessibility
];
