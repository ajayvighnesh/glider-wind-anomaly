#!/bin/sh
# Rebuild app/index.html from its parts: head.html, body.html, core.js (analysis) and app.js (interface).
cd "$(dirname "$0")"
{ cat head.html body.html; echo '<script>'; cat core.js; echo '</script>'; echo '<script>'; cat app.js; echo '</script>'; echo '</body></html>'; } > index.html
