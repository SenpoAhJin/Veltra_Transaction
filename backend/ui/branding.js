'use strict';
// Presentation only: never apply to stored names, identifiers, or API payloads.
window.VeltraBrand = Object.freeze({
  status(value) {
    const acronyms = new Set(['API', 'MFA', 'TOTP', 'PHP', 'JSON', 'CSV', 'SQL', 'RLS', 'UUID', 'HMAC', 'ID', 'IDs']);
    return String(value).replaceAll('_', ' ').replace(/\b[a-zA-Z]+\b/g, word =>
      word.toLowerCase() === 'postgresql' ? 'PostgreSQL' : word.toLowerCase() === 'ids' ? 'IDs' : acronyms.has(word.toUpperCase()) ? word.toUpperCase() : word[0].toUpperCase() + word.slice(1).toLowerCase());
  }
});
