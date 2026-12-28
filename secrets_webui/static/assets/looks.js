/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* How a section looks: its category, colour and picture. Guessed from the name;
   what the person chose under Appearance comes first. Knows nothing about the page. */
const looks = (() => {
  const HUES = ['green', 'blue', 'orange', 'purple', 'pink', 'yellow', 'teal'];
  const PICTURES = ['lock', 'database', 'bolt', 'home', 'shield', 'code', 'send', 'mail', 'globe', 'phone', 'coins', 'briefcase',
    'users', 'user', 'book', 'folder', 'image', 'palette', 'play', 'calendar', 'tag', 'star', 'flag', 'layers'];
  const GUESSES = [
    [/proxmox|kopia|backup|immich|database|postgres|mysql/, 'database'], [/n8n|netlify|vercel|coolify/, 'bolt'],
    [/home[ _-]?assistant|raspberry|orange[ _-]?pi/, 'home'], [/vaultwarden|windows|keystore|ssh|gpg/, 'shield'],
    [/git|forgejo|repo|open[ _-]?router|openai|anthropic/, 'code'], [/matrix|telegram|discord|slack|signal/, 'send'],
    [/mail|smtp|imap/, 'mail'], [/cloudflare|domain|dns/, 'globe'], [/stripe|paypal|bank/, 'coins'], [/phone|android/, 'phone'],
  ];
  const OTHER = { id: 'other', hue: 'teal' };
  const BUILT_IN = [
    { id: 'messaging', hue: 'purple', re: /matrix|discord|telegram|slack|signal|mail|smtp/ },
    { id: 'homelab', hue: 'green', re: /proxmox|home[ _-]?assistant|raspberry|orange[ _-]?pi|kopia|backup|vaultwarden|immich|coolify|n8n|docker|router/ },
    { id: 'services', hue: 'blue', re: /git|forgejo|netlify|vercel|open[ _-]?router|openai|anthropic|cloudflare|aws|azure|google|stripe/ },
    { id: 'keys', hue: 'pink', re: /keystore|windows|ssh|gpg|offline|pass|cert/ },
    { id: 'apps', hue: 'orange', re: /vikunja|notion|jira|crm|database|postgres|mysql/ },
    OTHER,
  ];
  const builtIn = (id) => BUILT_IN.find(c => c.id === id);
  function hueOf(name) { let h = 0; for (const c of name.toLowerCase()) h = (h * 31 + c.charCodeAt(0)) >>> 0; return HUES[h % HUES.length]; }
  function slug(name) { return name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''); }

  return {
    HUES, PICTURES, slug,
    CATEGORIES: BUILT_IN.map(c => c.id),
    isBuiltIn: (id) => !!builtIn(id),
    /* own: { category, hue, icon }, all optional. brands: a Set of slugs that have a logo.
       Returns { category, categoryHue, hue } and one of brand, icon or letter. */
    of(name, own = {}, brands = new Set()) {
      const low = name.toLowerCase();
      const cat = own.category ? builtIn(own.category) || { id: own.category, hue: hueOf(own.category) }
        : BUILT_IN.find(c => c.re?.test(low)) || OTHER;
      const look = { category: cat.id, categoryHue: cat.hue, hue: own.hue || cat.hue };
      const icon = own.icon || (!brands.has(slug(name)) && GUESSES.find(([re]) => re.test(low))?.[1]);
      if (icon) return { ...look, icon };
      return brands.has(slug(name)) ? { ...look, brand: slug(name) } : { ...look, letter: [...name.trim()][0].toUpperCase() };
    },
    /* Built-in categories first, then the person's own by name. */
    order: (ids) => [...BUILT_IN.filter(c => ids.includes(c.id)).map(c => c.id),
      ...ids.filter(id => !builtIn(id)).sort((a, b) => a.localeCompare(b))],
  };
})();
