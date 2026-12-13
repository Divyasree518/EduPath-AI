/* Optional runtime API endpoint configuration for static cloud hosting (Render).
 * During Render Static Site builds, inject window.EDUPATH_CONFIG.API_BASE_URL or use a /api/* rewrite rule.
 */
window.EDUPATH_CONFIG = window.EDUPATH_CONFIG || {
  API_BASE_URL: ''
};
