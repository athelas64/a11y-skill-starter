// Pattern heuristics the rule engines do not have (injected after inpage.js; needs window.__a11y).
// window.__a11y.patterns() → candidates [{check, criterion, cls, remark?, sel, snip, detail}]. A candidate is a
// prompt to verify, not a finding: references/checks.md says how each one is judged. Classes follow the brief:
// failure | best-practice | functional | other-legal; remark 'optional' = reported as a failure with the house
// sentence that the fix is optional but highly recommended.
(() => {
  const A = window.__a11y;
  if (!A || A.patterns) return;
  A.patterns = () => {
  const out = [];
  const add = (check, criterion, cls, el, detail, extra = {}) => out.push({ check, criterion, cls, ...extra, sel: el ? A.sel(el) : '', snip: el ? A.snip(el, 240) : '', detail });
  const vis = A.vis;
  const norm = (s) => (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const name = (e) => norm(A.name(e) || A.text(e) || e.value);
  const INTERACTIVE_ROLES = new Set(['link', 'button', 'checkbox', 'radio', 'textbox', 'combobox', 'listbox', 'option', 'menuitem',
    'menuitemcheckbox', 'menuitemradio', 'tab', 'switch', 'slider', 'spinbutton', 'searchbox', 'treeitem', 'gridcell', 'scrollbar',
    'group', 'dialog', 'alertdialog', 'region', 'tabpanel', 'document', 'application', 'img', 'figure', 'main', 'navigation',
    'heading', 'article', 'complementary', 'banner', 'contentinfo', 'form', 'search', 'list', 'listitem', 'table', 'row', 'cell',
    'columnheader', 'rowheader', 'grid', 'tree', 'treegrid', 'menu', 'menubar', 'tablist', 'toolbar', 'radiogroup', 'iframe',
    'video', 'audio', 'paragraph', 'status', 'alert', 'log', 'note', 'term', 'definition']);
  const handler = (e) => {
    const attrs = [...e.attributes].map(a => a.name + '=' + a.value);
    return e.hasAttribute('onclick') || attrs.some(a => /^(@click|x-on:click|v-on:click|ng-click|\(click\))/.test(a)) || /click->/.test(e.getAttribute('data-action') || '');
  };
  const inListItem = (e) => !!e.closest('li,[role=listitem]');
  const inCell = (e) => !!e.closest('td,th,[role=cell],[role=gridcell],[role=rowheader],[role=columnheader]');
  const inSentence = (e) => { const p = e.closest('p'); return !!(p && norm(p.innerText).length > norm(e.innerText).length + 15); };

  // 1. navigation / link groups not marked up as lists (1.3.1, reported with the optional-fix remark)
  const linkGroups = new Set();
  document.querySelectorAll('nav,[role=navigation]').forEach(nav => {
    if (!vis(nav)) return;
    const links = [...nav.querySelectorAll('a[href]')].filter(vis);
    const bare = links.filter(a => !inListItem(a));
    if (bare.length >= 2) { linkGroups.add(nav); add('nav-not-list', '1.3.1', 'failure', nav, `${bare.length} of ${links.length} links in this navigation are not list items`, { remark: 'optional' }); }
  });
  document.querySelectorAll('header,footer,aside,[role=banner],[role=contentinfo]').forEach(box => {
    if (!vis(box)) return;
    const seen = new Set();
    box.querySelectorAll('a[href]').forEach(a => {
      const parent = a.parentElement;
      if (!parent || seen.has(parent) || inListItem(a) || a.closest('nav,[role=navigation]') || inSentence(a)) return;
      seen.add(parent);
      const kids = [...parent.children].filter(vis);
      const linkKids = kids.filter(k => k.matches('a[href]') || (k.children.length === 1 && k.firstElementChild.matches('a[href]') && !norm(k.innerText).replace(norm(k.firstElementChild.innerText), '')));
      if (linkKids.length >= 3 && linkKids.length >= kids.length * 0.8) add('link-group-not-list', '1.3.1', 'failure', parent, `${linkKids.length} sibling links outside a list`, { remark: 'optional' });
    });
  });
  // list items whose only content is another list (a list nested for layout)
  document.querySelectorAll('li').forEach(li => {
    const kids = [...li.children];
    if (kids.length === 1 && kids[0].matches('ul,ol') && !norm([...li.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('')) && vis(li))
      add('list-wraps-list', '1.3.1', 'failure', li, 'a list item that only wraps another list — two independent groups nested as one', { remark: 'optional' });
  });

  // helpers for numbered content: a leaf element that holds only a step number, and whether it is hidden from AT
  const hiddenAT = (e) => !!(e && e.closest('[aria-hidden=true]'));
  const numeralLeaf = (el) => [...el.querySelectorAll('*')].find(x => x.children.length === 0 && /^\s*0?\d{1,2}\.?\s*$/.test(x.textContent) && vis(x));

  // 2. visually numbered sequences outside <ol>; numbers hidden with aria-hidden → 1.1.1 + 1.3.1
  //    (house rule 2026-10-06: visible step numbers hidden from assistive technology are a high-severity failure)
  const marker = (el) => {
    const t = norm(el.innerText);
    let m = t.match(/^(?:krok|step|schritt)\s*0?(\d{1,2})\b/) || t.match(/^0?(\d{1,2})(?:[.)]|\s|$)/);
    if (m) return +m[1];
    const leaf = [...el.querySelectorAll('*')].find(x => x.children.length === 0 && /^\s*0?\d{1,2}\.?\s*$/.test(x.textContent));
    return leaf ? parseInt(leaf.textContent, 10) : null;
  };
  document.querySelectorAll('body *').forEach(box => {
    const kids = [...box.children].filter(vis);
    if (kids.length < 3 || box.matches('ol,ul,[role=list],table,tbody,thead,tr,select,nav')) return;
    const nums = kids.map(marker);
    let run = 0, best = 0;
    nums.forEach((n, i) => { run = (n !== null && (i === 0 ? n === 1 : nums[i - 1] !== null && n === nums[i - 1] + 1)) ? (i === 0 || run ? run + 1 : 1) : (n === 1 ? 1 : 0); best = Math.max(best, run); });
    if (best >= 3 && !kids.some(k => k.matches('li,[role=listitem]')) && !box.closest('ol,[role=list]')) {
      const leaves = kids.map(numeralLeaf).filter(Boolean);
      const hidden = leaves.length >= 3 && leaves.every(hiddenAT);
      add('numbered-not-list', hidden ? '1.1.1; 1.3.1' : '1.3.1', 'failure', box, `${best} consecutively numbered blocks (${nums.filter(n => n !== null).join(', ')}) without list markup${hidden ? '; the numbers are aria-hidden' : ''}`,
        hidden ? { hint: 'house rule: visible numbers hidden from AT → 1.1.1 + 1.3.1, severity high' } : {});
    }
  });

  // 2b. lists whose numbering does not reach assistive technology (house rule 2026-10-06; an audited site):
  //     an <ol>/<ul> without rendered markers whose visible numbers are aria-hidden reaches screen readers as an
  //     unordered list (1.1.1 + 1.3.1, high); a <ul> with visibly numbered items is ordered content marked up as
  //     unordered (1.3.1, low–medium, never optional). An <ol> with its markers shown is fine even if it repeats them.
  document.querySelectorAll('ol,ul,[role=list]').forEach(list => {
    if (!vis(list) || list.closest('nav,[role=navigation]')) return;
    const items = [...list.children].filter(k => k.matches('li,[role=listitem]') && vis(k));
    if (items.length < 2) return;
    const nums = items.map(marker);
    if (!nums.every((n, i) => n === i + 1)) return;
    const markerShown = items.some(li => { const c = getComputedStyle(li); return c.display === 'list-item' && c.listStyleType !== 'none'; });
    const leaves = items.map(numeralLeaf);
    const hidden = leaves.every(l => l && hiddenAT(l));
    if (hidden && !markerShown) add('ordered-markers-hidden', '1.1.1; 1.3.1', 'failure', list, `${items.length} items numbered ${nums.join(', ')} on screen; the numbers are aria-hidden and the list renders no markers — screen readers get an unordered list`, { hint: 'house rule: 1.1.1 + 1.3.1, severity high' });
    else if (list.matches('ul') && !hidden) add('ordered-as-unordered', '1.3.1', 'failure', list, `a <ul> whose ${items.length} items are numbered ${nums.join(', ')} — ordered content marked up as an unordered list`, { hint: 'house rule: 1.3.1, low–medium, never optional' });
  });

  // 3. repeated or context-less link/button names (2.4.4 links, 2.4.6 buttons; 2.4.9 best practice when context exists)
  const GENERIC = /^(viac|čítať viac|zistiť viac|dozvedieť sa viac|tu|sem|klikni(te)? sem|kliknite tu|zobraziť|detail|detaily|odkaz|more|read more|learn more|here|click here|show|details|link|weiter|mehr|hier)$/;
  const groups = {};
  document.querySelectorAll('a[href],button,[role=button],[role=link],input[type=submit],input[type=button]').forEach(e => {
    if (!vis(e)) return; const n = name(e); if (!n) return;
    const shown = norm(e.innerText || e.value);
    if (shown && n !== shown && n.startsWith(shown) && n.length > shown.length + 2) return;   // „Zobraziť : zmluva.pdf“ — context added
    const kind = e.matches('a[href],[role=link]') ? 'link' : 'button';
    (groups[kind + '|' + n] = groups[kind + '|' + n] || []).push(e);
  });
  Object.entries(groups).forEach(([k, els]) => {
    const [kind, n] = k.split('|');
    const targets = new Set(els.map(e => e.getAttribute('href') || e.getAttribute('formaction') || A.sel(e)));
    const repeated = els.length >= 2 && (kind === 'button' || targets.size >= 2);
    const generic = GENERIC.test(n);
    if (!repeated && !generic) return;
    const noCtx = els.filter(e => !inListItem(e) && !inCell(e) && !inSentence(e));
    const crit = kind === 'link' ? '2.4.4' : '2.4.6';
    if (noCtx.length) add(kind === 'link' ? 'link-purpose' : 'button-purpose', crit, 'failure', noCtx[0], `${els.length}× „${n}“ (${targets.size} different targets), ${noCtx.length} without programmatic context`, { count: els.length, sels: els.slice(0, 12).map(A.sel) });
    else if (kind === 'link') add('link-purpose-only', '2.4.9', 'best-practice', els[0], `${els.length}× „${n}“ — context is programmatic (list item / cell / sentence), but the names alone do not say where they lead`, { count: els.length });
  });

  // 4. focusable elements without a widget role; aria-disabled on non-widgets
  document.querySelectorAll('[tabindex]').forEach(e => {
    if (e.tabIndex < 0 || !vis(e) || e.matches('a[href],button,input,select,textarea,summary,iframe,[contenteditable]')) return;
    const role = A.role(e) || '';
    if (!INTERACTIVE_ROLES.has(role)) add('focusable-no-role', '4.1.2', 'failure', e, `tab stop with role „${role || 'none'}“ and name „${A.name(e) || ''}“`);
  });
  document.querySelectorAll('[aria-disabled=true]').forEach(e => {
    const role = A.role(e) || '';
    if (vis(e) && !/^(button|link|checkbox|radio|menuitem|menuitemcheckbox|menuitemradio|option|tab|switch|textbox|combobox|slider|spinbutton|gridcell|treeitem|listbox|searchbox|scrollbar)$/.test(role))
      add('aria-disabled-non-widget', '4.1.2', 'failure', e, `aria-disabled on role „${role || 'none'}“`);
  });

  // 5. names that come only from title
  document.querySelectorAll('a[href],button,[role=button],[role=link]').forEach(e => {
    if (!vis(e) || e.hasAttribute('aria-label') || e.hasAttribute('aria-labelledby')) return;
    const t = e.getAttribute('title'); const n = A.name(e);
    if (t && n && norm(t) === norm(n) && !norm(e.innerText) && ![...e.querySelectorAll('img[alt]')].some(i => norm(i.alt)))
      add('name-from-title-only', '2.4.4', 'failure', e, `accessible name „${n}“ comes only from the title attribute`);
  });

  // 6. links that go nowhere or act as buttons; buttons that navigate (4.1.2; functional for dead links)
  document.querySelectorAll('a').forEach(a => {
    if (!vis(a)) return;
    const href = (a.getAttribute('href') || '').trim();
    const method = a.getAttribute('data-turbo-method') || a.getAttribute('data-method');
    if (method && method.toLowerCase() !== 'get') add('link-as-button', '4.1.2', 'failure', a, `link performs a ${method.toUpperCase()} action (${a.hasAttribute('data-turbo-method') ? 'data-turbo-method' : 'data-method'}) — a button by function`);
    else if (/^javascript:/i.test(href) || href === '#' || href === '') {
      if (handler(a) || a.getAttribute('role') === 'button') add('link-as-button', '4.1.2', 'failure', a, `href="${href}" with a script action — a button by function`);
      else if (!a.hasAttribute('aria-disabled')) add('link-to-nowhere', '—', 'functional', a, `href="${href}" and no handler found in the markup — verify by activating it`);
    }
  });
  document.querySelectorAll('button,[role=button],input[type=button]').forEach(b => {
    const oc = b.getAttribute('onclick') || '';
    if (vis(b) && (/location(\.href)?\s*=|window\.open|location\.assign/.test(oc) || b.hasAttribute('data-href')))
      add('button-as-link', '4.1.2', 'failure', b, 'button navigates to another page — a link by function');
  });

  // 7. current page in navigation: aria-current missing; current item distinguished by colour only
  document.querySelectorAll('nav,[role=navigation]').forEach(nav => {
    if (!vis(nav)) return;
    const links = [...nav.querySelectorAll('a[href]')].filter(vis);
    const here = links.find(a => { const h = a.getAttribute('href') || ''; if (h.startsWith('#')) return false; try { const u = new URL(a.href); return u.pathname === location.pathname && u.origin === location.origin && !u.hash; } catch (e) { return false; } });
    if (!here) return;
    if (!here.hasAttribute('aria-current')) add('current-no-aria-current', '1.3.1; 4.1.2', 'failure', here, `link to the current page „${A.name(here)}“ has no aria-current`);
    const peer = links.find(a => a !== here && a.getAttribute('href') !== '#' && a.parentElement && here.parentElement && a.parentElement.tagName === here.parentElement.tagName);
    if (peer) {
      const st = (e) => { const c = getComputedStyle(e), b = getComputedStyle(e, '::before'), f = getComputedStyle(e, '::after');
        return { deco: c.textDecorationLine, weight: c.fontWeight, style: c.fontStyle, border: ['Top', 'Right', 'Bottom', 'Left'].map(s => c['border' + s + 'Style'] + c['border' + s + 'Width']).join(','), outline: c.outlineStyle, shadow: c.boxShadow,
          before: b.content !== 'none' && b.content !== 'normal' ? b.content + b.width + b.height : '', after: f.content !== 'none' && f.content !== 'normal' ? f.content + f.width + f.height : '', color: c.color, bg: c.backgroundColor }; };
      const s1 = st(here), s2 = st(peer);
      const shapeSame = ['deco', 'weight', 'style', 'border', 'outline', 'shadow', 'before', 'after'].every(k => s1[k] === s2[k]);
      if (shapeSame && (s1.color !== s2.color || s1.bg !== s2.bg)) add('current-colour-only', '1.4.1', 'failure', here, 'the current item differs from the others only by colour (no underline, weight, border, marker)');
    }
  });

  // 8. required-field asterisk: explained, and the explanation placed before the form (3.3.2 + house rule)
  const reqText = /(\*\s*[-–—=:]?\s*(označuje|znamená|sú|je|pole|polia|povinn|required|mandatory|pflicht))|((povinn\w*|required|mandatory)\s*(údaj|pol|field)?\w*\s*[(]?\s*\*)|(označen\w*\s*\*)|(marked\s*(with)?\s*(an?)?\s*\*)/i;
  const stars = [...document.querySelectorAll('label,legend,span,abbr,strong,b,sup')].filter(e => vis(e) && e.children.length <= 2 && /\*\s*$/.test(e.textContent.trim()) && e.textContent.trim().length < 140);
  if (stars.length) {
    const firstStar = stars[0];
    const expl = [...document.querySelectorAll('p,div,span,small,legend,li,label')].filter(e => vis(e) && e.children.length <= 3 && reqText.test(e.textContent) && e.textContent.length < 300);
    if (!expl.length) add('asterisk-unexplained', '3.3.2', 'failure', firstStar, `${stars.length} field label(s) end with „*“ and the page does not say what it means`);
    else if (!expl.some(e => e.compareDocumentPosition(firstStar) & Node.DOCUMENT_POSITION_FOLLOWING)) add('asterisk-explained-after', '3.3.2', 'best-practice', expl[0], 'the meaning of „*“ is explained only after the first marked field — house rule: before the form');
  }

  // 9. passwords: rules shown before typing, paste allowed, autocomplete (3.3.2, 3.3.8, 1.3.5)
  document.querySelectorAll('input[type=password]').forEach(p => {
    if (!vis(p)) return;
    const form = p.closest('form') || document.body;
    const constrained = p.hasAttribute('pattern') || p.hasAttribute('minlength') || p.hasAttribute('maxlength');
    const described = (p.getAttribute('aria-describedby') || '').split(/\s+/).map(id => document.getElementById(id)).filter(Boolean).map(e => e.textContent).join(' ');
    const before = [...form.querySelectorAll('p,small,span,div,li,label')].filter(e => vis(e) && e.children.length <= 3 && (e.compareDocumentPosition(p) & Node.DOCUMENT_POSITION_FOLLOWING) && /(\d+\s*(znak|znakov|charakter|characters|zeichen))|(veľk\w* písmen|číslic|special|uppercase|digit|Großbuch)/i.test(e.textContent));
    if (constrained && !before.length && !/\d/.test(described)) add('password-rules-hidden', '3.3.2', 'failure', p, `password field with ${['pattern', 'minlength', 'maxlength'].filter(x => p.hasAttribute(x)).join('/')} and no rule text before it`);
    if (/return\s+false|preventDefault/.test(p.getAttribute('onpaste') || '')) add('password-paste-blocked', '3.3.8', 'failure', p, 'pasting into the password field is blocked (password managers fail)');
    const ac = (p.getAttribute('autocomplete') || '').toLowerCase();
    if (!/(current|new)-password/.test(ac)) add('password-autocomplete', '1.3.5', 'failure', p, `password field autocomplete="${ac || '(none)'}" — expected current-password or new-password`);
  });

  // 10. autocomplete on fields about the user (1.3.5)
  const TOKENS = new Set('name honorific-prefix given-name additional-name family-name honorific-suffix nickname username new-password current-password one-time-code organization-title organization street-address address-line1 address-line2 address-line3 address-level4 address-level3 address-level2 address-level1 country country-name postal-code cc-name cc-given-name cc-additional-name cc-family-name cc-number cc-exp cc-exp-month cc-exp-year cc-csc cc-type transaction-currency transaction-amount language bday bday-day bday-month bday-year sex url photo tel tel-country-code tel-national tel-area-code tel-local tel-local-prefix tel-local-suffix tel-extension email impp webauthn off on'.split(' '));
  const W = (s) => new RegExp('(^|[^a-zà-ž])(' + s + ')([^a-zà-ž]|$)');   // whole words: "sort" must not match "ort"
  const PURPOSE = [[W('e-?mail'), 'email'], [W('tel|telefón|telefon|phone|mobil|mobilné číslo'), 'tel'], [W('meno a priezvisko|full ?name|celé meno|meno|name|vaše meno'), 'name'], [W('krstné meno|first ?name|given ?name|vorname'), 'given-name'], [W('priezvisko|last ?name|surname|family ?name|nachname'), 'family-name'],
    [W('ulica|street|adresa|address|straße'), 'street-address'], [W('psč|postal ?code|zip|plz'), 'postal-code'], [W('mesto|obec|city|town|ort'), 'address-level2'], [W('krajina|štát|country|land'), 'country-name'], [W('dátum narodenia|birth ?date|date of birth|geburtsdatum'), 'bday'], [W('organizácia|firma|company|organi[sz]ation'), 'organization']];
  document.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=submit]):not([type=button]):not([type=file]):not([type=password]),select,textarea').forEach(f => {
    if (!vis(f)) return;
    const label = norm((f.labels && f.labels[0] && f.labels[0].innerText) || A.name(f) || f.name || f.id);
    const ac = (f.getAttribute('autocomplete') || '').toLowerCase().trim();
    const tokens = ac.split(/\s+/).filter(Boolean);
    const field = tokens.filter(t => !/^section-/.test(t) && !/^(shipping|billing|home|work|mobile|fax|pager|webauthn)$/.test(t)).pop();
    if (ac && field && !TOKENS.has(field)) { add('autocomplete-invalid', '1.3.5', 'failure', f, `autocomplete="${ac}" is not a valid token`); return; }
    const hit = f.type === 'email' ? [null, 'email'] : f.type === 'tel' ? [null, 'tel'] : PURPOSE.find(([re, tok]) => (f.tagName !== 'SELECT' || tok === 'country-name') && (re.test(label) || re.test(norm(f.name).replace(/[_\-\[\]]+/g, ' '))));
    if (hit && (!ac || ac === 'on')) add('autocomplete-missing', '1.3.5', 'failure', f, `field „${label}“ looks like ${hit[1]} but has no autocomplete token`);
  });

  // 11. accessibility overlays (bad practice; the audit is repeated with the overlay blocked)
  const OVERLAYS = [[/userway/i, 'UserWay'], [/acsbapp|accessibe/i, 'accessiBe'], [/audioeye/i, 'AudioEye'], [/equalweb|nagishli/i, 'EqualWeb'], [/maxaccess|accessibilityadapter/i, 'Max Access'],
    [/userway\.org|uwy/i, 'UserWay'], [/recite\.me|reciteme/i, 'Recite Me'], [/eye-able/i, 'Eye-Able'], [/allyable/i, 'Allyable'], [/onlineada|accessibility-widget/i, 'accessibility widget'], [/wah[\-_]|wp-accessibility-helper/i, 'WP Accessibility Helper'], [/enable\.co\.il|enablejs/i, 'Enable'], [/sienna|accessibility-plugin-onetap|onetap/i, 'accessibility plugin']];
  const found = new Map();
  [...document.scripts].forEach(s => { const src = s.src || ''; OVERLAYS.forEach(([re, n]) => { if (re.test(src)) found.set(n, src); }); });
  ['#userwayAccessibilityIcon', '.uwy', '.acsb-trigger', '#acsb', '#INDmenu-btn', '.asw-menu-btn', '#ae_launcher', '#reciteme-button'].forEach(s => { const e = document.querySelector(s); if (e) found.set(s, A.sel(e)); });
  found.forEach((src, n) => add('overlay', '—', 'best-practice', null, `accessibility overlay detected: ${n} (${String(src).slice(0, 120)}) — report as bad practice and test with it blocked`));

  // 12. language of parts: English UI text on a page in another language (3.1.2) — a heuristic, verify each hit
  const pageLang = (document.documentElement.lang || '').slice(0, 2).toLowerCase();
  if (pageLang && pageLang !== 'en') {
    const EN = /\b(the|and|your|please|click|protected by|file chosen|no file|submit|cancel|close|loading|search|sign in|log in|privacy|powered by|learn more|read more|accept all|reject all|cookies? settings)\b/i;
    const seen = new Set();
    document.querySelectorAll('body *').forEach(e => {
      if (!vis(e) || e.closest('[lang]:not(html)') || e.closest('script,style,code,pre,kbd,samp')) return;
      const own = [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').replace(/\s+/g, ' ').trim();
      if (own.length < 4 || own.length > 120 || seen.has(own)) return;
      const words = own.split(' ');
      if (EN.test(own) && !/[áäčďéíĺľňóôŕšťúýžěřůöüß]/i.test(own) && words.length <= 12) { seen.add(own); add('lang-part-english', '3.1.2', 'failure', e, `„${own}“ looks English on a page with lang="${pageLang}" and has no lang attribute`); }
    });
    // native file inputs show the browser's own (English) label: not the site's text, ignore
  }

  // 13. skip link: first focusable element is an in-page link whose target exists (2.4.1); activation is in interact
  const firstFocusable = [...document.querySelectorAll(A.FOCUSABLE)].find(e => A.isFocusable(e));
  if (firstFocusable && firstFocusable.matches('a[href^="#"]') && /(preskočiť|preskoč|prejsť na (hlavný )?obsah|na (hlavný )?obsah|skip|jump to (main )?content|zum (haupt)?inhalt|přeskočit|přejít na obsah)/i.test(A.name(firstFocusable) || firstFocusable.textContent)) {
    const id = decodeURIComponent(firstFocusable.getAttribute('href').slice(1));
    if (id && !document.getElementById(id)) add('skip-link-target-missing', '2.4.1', 'failure', firstFocusable, `skip link points to #${id}, which does not exist`);
  }

  // 14. search and sitemap (2.4.5 Multiple Ways; house rule for large sites) — presence on this page, aggregated later
  const search = document.querySelector('[role=search],input[type=search],form[action*=search],form[action*=hlad],form[action*=vyhlad],form[action*=suche]');
  const sitemap = [...document.querySelectorAll('a[href]')].find(a => /(mapa\s+(stránok|stránky|sídla|webu|stránek|webových stránok)|sitemap|site map)/i.test(A.name(a) || ''));
  out.push({ check: 'multiple-ways-info', criterion: '2.4.5', cls: 'info', sel: '', snip: '', detail: `search: ${search ? A.sel(search) : 'none'}; sitemap link: ${sitemap ? sitemap.getAttribute('href') : 'none'}`, search: !!search, sitemap: sitemap ? sitemap.getAttribute('href') : null });

  // media inventory (1.2.x, 1.4.2, 2.2.2; EN 7.x): what plays, with which alternatives — decides whether the media
  // clauses apply (clauses.py --conditions video=…) and prompts the manual checks
  const media = [];
  document.querySelectorAll('video,audio').forEach(m => {
    const tracks = [...m.querySelectorAll('track')].map(t => (t.kind || 'subtitles') + (t.srclang ? ':' + t.srclang : ''));
    const box = m.closest('figure,section,article,div,li');
    const near = box && !box.matches('main,body') ? A.text(box, 600) : A.text(m.nextElementSibling, 200);   // a transcript follows its media
    const item = { kind: m.tagName.toLowerCase(), sel: A.sel(m), src: (m.currentSrc || m.getAttribute('src') || '').slice(0, 120), controls: m.hasAttribute('controls'),
      autoplay: m.hasAttribute('autoplay'), muted: m.muted, loop: m.hasAttribute('loop'), tracks, transcript: /prepis|transcript|transkript/i.test(near), visible: vis(m) };
    media.push(item);
    if (item.kind === 'video' && !tracks.some(t => /^(captions|subtitles)/.test(t))) add('media-no-captions', '1.2.2', 'failure', m, 'video without a captions/subtitles track — verify it has speech, and whether captions are burnt in or offered by the player');
    if (item.kind === 'video' && !tracks.some(t => /^descriptions/.test(t)) && !item.transcript) add('media-no-description', '1.2.3; 1.2.5', 'failure', m, 'video without an audio-description track or a transcript nearby — verify whether visual information is lost');
    if (item.kind === 'audio' && !item.transcript) add('media-no-transcript', '1.2.1', 'failure', m, 'audio without a transcript nearby');
    if (item.autoplay && !item.muted) add('media-autoplay-sound', '1.4.2', 'failure', m, 'media starts playing with sound on load — must stop within 3 s or offer a control');
    if (!item.controls && vis(m)) add('media-no-controls', '2.1.1; 4.1.2', 'failure', m, 'media element without native controls — check the custom player by keyboard and screen reader');
  });
  document.querySelectorAll('iframe').forEach(f => {
    const src = f.getAttribute('src') || f.dataset.src || '';
    const pm = src.match(/(youtube(-nocookie)?\.com|youtu\.be|vimeo\.com|dailymotion|soundcloud|spotify|ted\.com|facebook\.com\/plugins\/video|player\.|stream|mixcloud|anchor\.fm|podbean)/i);
    if (pm) media.push({ kind: 'embedded player', sel: A.sel(f), src: src.slice(0, 120), title: f.getAttribute('title'), captionsParam: /cc_load_policy=1|texttrack|captions/i.test(src), visible: vis(f) });
  });
  document.querySelectorAll('img').forEach(i => { if (/\.gif(\?|$)/i.test(i.getAttribute('src') || '') && vis(i)) media.push({ kind: 'animated gif?', sel: A.sel(i), src: (i.getAttribute('src') || '').slice(0, 120) }); });
  document.querySelectorAll('marquee,blink,[data-autoplay],[data-ride=carousel],.swiper,.slick-slider,.splide,.glide,.carousel').forEach(e => {
    if (!vis(e)) return;
    media.push({ kind: 'moving content', sel: A.sel(e), cls: (e.className || '').toString().slice(0, 60) });
    add('moving-content', '2.2.2', 'failure', e, 'carousel / moving content — check it can be paused, stopped or hidden, and stops after 5 s if it starts by itself');
  });
  const infinite = [...document.querySelectorAll('body *')].filter(e => { if (!vis(e)) return false; const c = getComputedStyle(e); return c.animationName !== 'none' && c.animationIterationCount === 'infinite' && parseFloat(c.animationDuration) > 0; });
  infinite.filter(e => !/spin|loader|loading|pulse/i.test((e.className || '').toString())).slice(0, 5).forEach(e => add('infinite-animation', '2.2.2', 'failure', e, `CSS animation „${getComputedStyle(e).animationName}“ repeats forever — needs a pause control unless it is essential (spinners are not reported)`));
  out.push({ check: 'media-inventory', criterion: '1.2.x; 7.x', cls: 'info', sel: '', snip: '', detail: `${media.length} media item(s)`, media });

  // 15. groups of parallel cards with headings that are not a list (1.3.1, optional-fix remark; house rule 2026-10-06).
  //     `variant` (article / div / section) lets aggregate.py show the same visual pattern coded in different ways.
  document.querySelectorAll('main *').forEach(box => {
    if (!vis(box) || box.matches('ol,ul,[role=list],nav,table,tbody,tr,form,select') || box.closest('ol,ul,[role=list],nav,[role=navigation],[class*=accordion],[role=tablist],table,form')) return;
    const cs = getComputedStyle(box);
    if (!(cs.display.includes('grid') || (cs.display.includes('flex') && cs.flexWrap === 'wrap'))) return;
    const kids = [...box.children].filter(vis);
    if (kids.length < 3) return;
    const tag = kids[0].tagName;
    if (!kids.every(k => k.tagName === tag && k.querySelector('h2,h3,h4,h5,h6,[role=heading]')) || kids.some(k => k.querySelector('button[aria-expanded]'))) return;
    if (out.some(o => o.check === 'numbered-not-list' && o.sel === A.sel(box))) return;   // already reported as steps
    add('card-group-not-list', '1.3.1', 'failure', box, `${kids.length} parallel <${tag.toLowerCase()}> cards with headings, not marked up as a list`, { remark: 'optional', variant: tag.toLowerCase() });
  });

  // 16. colour legends whose swatches have no text alternative (1.1.1; house rule 2026-10-06: failure, medium) —
  //     entries made of an empty coloured box followed by a short text (an audited site)
  const isSwatch = (e) => {
    if (!e || !vis(e) || norm(e.textContent) || e.querySelector('img,svg')) return false;
    const r = e.getBoundingClientRect(); if (r.width > 32 || r.height > 32 || r.width < 4 || r.height < 4) return false;
    const bg = getComputedStyle(e).backgroundColor;
    return !!bg && !/rgba\(0, 0, 0, 0\)|transparent/.test(bg) && !((e.getAttribute('role') === 'img') && (e.getAttribute('aria-label') || '').trim());
  };
  document.querySelectorAll('body *').forEach(box => {
    const kids = [...box.children].filter(vis);
    if (kids.length < 2) return;
    const entries = kids.filter(k => isSwatch(k.firstElementChild) && norm(k.textContent).length > 0 && norm(k.textContent).length <= 40);
    if (entries.length >= 2 && entries.length === kids.length)
      add('legend-swatch-hidden', '1.1.1', 'failure', box, `colour legend „${entries.map(e => norm(e.textContent)).join(' / ')}“ — the colour swatches have no text alternative`, { hint: 'house rule: 1.1.1, severity medium' });
  });

  // 17. a short status label beside a card heading, not part of it (best practice: in the heading, or describedby)
  document.querySelectorAll('h2,h3,h4,h5,h6').forEach(h => {
    if (!vis(h)) return;
    const card = h.closest('article,li,section,div'); if (!card) return;
    const hr = h.getBoundingClientRect();
    const lab = [...card.querySelectorAll('span,p,strong,b,div')].find(e => {
      if (e === h || h.contains(e) || e.contains(h) || !vis(e) || e.children.length) return false;
      const t = norm(e.textContent); if (t.length < 3 || t.length > 30) return false;
      const c = getComputedStyle(e); if (c.textTransform !== 'uppercase' && +c.fontWeight < 600) return false;
      const r = e.getBoundingClientRect(); return r.top < hr.bottom && r.bottom > hr.top && r.left >= hr.right;
    });
    if (lab && !h.getAttribute('aria-describedby')) add('status-label-outside-heading', '—', 'best-practice', h, `heading „${norm(h.innerText).slice(0, 60)}“ with the label „${norm(lab.textContent)}“ beside it, not part of the heading`);
  });

  // 18. eyebrow labels above headings — inventory for the NVDA planner, who decides which ones carry information
  const eyebrows = [];
  document.querySelectorAll('h1,h2,h3').forEach(h => {
    const p = h.previousElementSibling;
    if (p && vis(p) && !p.matches('h1,h2,h3,h4,h5,h6') && norm(p.textContent) && norm(p.textContent).length <= 30 && getComputedStyle(p).textTransform === 'uppercase')
      eyebrows.push({ eyebrow: norm(p.textContent), heading: norm(h.innerText).slice(0, 60), hiddenFromAT: hiddenAT(p), sel: A.sel(p) });
  });
  if (eyebrows.length) out.push({ check: 'eyebrow-inventory', criterion: '1.3.1 (planner decides)', cls: 'info', sel: '', snip: '', detail: `${eyebrows.length} eyebrow label(s) above headings`, eyebrows });

  // 19. landmark names checked against established terms (functional: terminology; an audited site „Drobková navigácia“)
  const TERMS = [[/drobkov[áa]\s+navig/i, 'Omrvinková navigácia (ID-SK)']];
  document.querySelectorAll('nav[aria-label],[role=navigation][aria-label],[role=region][aria-label],section[aria-label],aside[aria-label]').forEach(n => {
    const l = n.getAttribute('aria-label') || ''; const t = TERMS.find(([re]) => re.test(l));
    if (t) add('landmark-label-terms', '—', 'functional', n, `landmark named „${l}“ — the established term is „${t[1]}“`);
  });

  // navigation inventory for cross-page comparison (3.2.3 consistent navigation, information-architecture gaps)
  const navs = [...document.querySelectorAll('nav,[role=navigation]')].filter(vis).map(n => ({ name: A.name(n) || '', sel: A.sel(n), links: [...n.querySelectorAll('a[href]')].filter(vis).map(a => [A.name(a) || A.text(a), a.getAttribute('href')]) }));
  out.push({ check: 'nav-inventory', criterion: '3.2.3', cls: 'info', sel: '', snip: '', detail: `${navs.length} navigation region(s)`, navs });

  return out;
  };
})();
