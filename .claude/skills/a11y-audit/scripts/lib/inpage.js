// In-page helpers, injected as a script tag. Everything hangs off window.__a11y.
(() => {
  if (window.__a11y) return;
  const A = {};

  A.vis = (el) => {
    if (!el || !el.getClientRects || !el.getClientRects().length) return false;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };

  A.sel = (el) => {
    if (!el || el.nodeType !== 1) return '';
    if (el.id) return '#' + CSS.escape(el.id);
    const parts = [];
    while (el && el.nodeType === 1 && el !== document.documentElement) {
      let p = el.tagName.toLowerCase();
      if (el.id) { parts.unshift('#' + CSS.escape(el.id)); break; }
      const sib = el.parentElement ? [...el.parentElement.children].filter(c => c.tagName === el.tagName) : [];
      if (sib.length > 1) p += `:nth-of-type(${sib.indexOf(el) + 1})`;
      parts.unshift(p);
      el = el.parentElement;
    }
    return parts.join(' > ');
  };

  A.snip = (el, n = 300) => (el && el.outerHTML ? el.outerHTML.replace(/\s+/g, ' ').slice(0, n) : '');
  A.text = (el, n = 120) => (el ? (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, n) : '');

  // computedName/computedRole need --enable-blink-features=ComputedAccessibilityInfo
  A.name = (el) => (el && 'computedName' in el ? el.computedName : null);
  A.role = (el) => (el && 'computedRole' in el ? el.computedRole : null);

  A.FOCUSABLE = 'a[href],area[href],button,input:not([type=hidden]),select,textarea,iframe,summary,[tabindex],[contenteditable=""],[contenteditable=true],audio[controls],video[controls]';

  A.isFocusable = (el) => el.matches(A.FOCUSABLE) && !el.disabled && el.tabIndex >= 0;

  A.describe = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return {
      sel: A.sel(el), tag: el.tagName.toLowerCase(), role: A.role(el), name: A.name(el),
      text: A.text(el, 80), id: el.id || null, cls: (el.className && el.className.baseVal === undefined ? el.className : '') .toString().slice(0, 200),
      rect: { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) },
      snip: A.snip(el, 220),
    };
  };

  A.structure = () => {
    const out = { url: location.href, title: document.title, lang: document.documentElement.getAttribute('lang'), dir: document.documentElement.getAttribute('dir') };
    const landmarkRoles = ['banner', 'navigation', 'main', 'contentinfo', 'complementary', 'region', 'search', 'form'];
    out.landmarks = [...document.querySelectorAll('*')].filter(e => landmarkRoles.includes(A.role(e)) && A.vis(e))
      .map(e => ({ role: A.role(e), name: A.name(e), tag: e.tagName.toLowerCase(), sel: A.sel(e) }));
    out.headings = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6,[role=heading]')].filter(A.vis)
      .map(e => ({ level: e.getAttribute('aria-level') || e.tagName.slice(1), text: A.text(e, 100), name: A.name(e), sel: A.sel(e) }));
    out.links = [...document.querySelectorAll('a')].filter(A.vis).map(e => ({ name: A.name(e), text: A.text(e, 80), href: e.getAttribute('href'), target: e.getAttribute('target'), title: e.getAttribute('title'), sel: A.sel(e) }));
    out.buttons = [...document.querySelectorAll('button,[role=button],input[type=submit],input[type=button]')].filter(A.vis)
      .map(e => ({ tag: e.tagName.toLowerCase(), role: A.role(e), name: A.name(e), text: A.text(e, 80), expanded: e.getAttribute('aria-expanded'), pressed: e.getAttribute('aria-pressed'), controls: e.getAttribute('aria-controls'), disabled: e.disabled || e.getAttribute('aria-disabled'), title: e.getAttribute('title'), sel: A.sel(e) }));
    out.fields = [...document.querySelectorAll('input:not([type=hidden]),select,textarea')]
      .map(e => ({ tag: e.tagName.toLowerCase(), type: e.type, id: e.id, nameAttr: e.name, visible: A.vis(e), role: A.role(e), accName: A.name(e),
        labels: e.labels ? [...e.labels].map(l => A.text(l, 120)) : [], placeholder: e.placeholder || null, required: e.required, ariaRequired: e.getAttribute('aria-required'),
        autocomplete: e.getAttribute('autocomplete'), describedby: e.getAttribute('aria-describedby'), invalid: e.getAttribute('aria-invalid'), inputmode: e.getAttribute('inputmode'), sel: A.sel(e) }));
    out.images = [...document.querySelectorAll('img,[role=img],svg')].filter(A.vis).map(e => ({ tag: e.tagName.toLowerCase(), alt: e.getAttribute('alt'), role: A.role(e), name: A.name(e), ariaHidden: e.closest('[aria-hidden=true]') ? true : false, focusable: e.getAttribute('focusable'), src: (e.getAttribute('src') || '').slice(0, 120), sel: A.sel(e) }));
    out.iframes = [...document.querySelectorAll('iframe')].map(e => ({ title: e.getAttribute('title'), src: (e.getAttribute('src') || e.dataset.src || '').slice(0, 150), visible: A.vis(e), sel: A.sel(e) }));
    const ids = {}; document.querySelectorAll('[id]').forEach(e => { ids[e.id] = (ids[e.id] || 0) + 1; });
    out.duplicateIds = Object.entries(ids).filter(([, n]) => n > 1);
    out.positiveTabindex = [...document.querySelectorAll('[tabindex]')].filter(e => e.tabIndex > 0).map(A.describe);
    // mouse-only click handlers (Alpine @click / x-on:click, Stimulus click->) on non-focusable, non-native elements
    const handlers = [...document.querySelectorAll('*')].filter(e => {
      const attrs = [...e.attributes].map(a => a.name + '=' + a.value);
      const hasClick = attrs.some(a => /^(@click|x-on:click)[^=]*=/.test(a)) || /click->/.test(e.getAttribute('data-action') || '') || e.hasAttribute('onclick');
      return hasClick && !A.isFocusable(e) && !e.matches('label') && A.vis(e);
    });
    out.mouseOnly = handlers.map(A.describe);
    // cursor:pointer on non-focusable leaves (possible mouse-only controls)
    out.pointerNonFocusable = [...document.querySelectorAll('div,span,li,img,svg,p,td,tr')].filter(e => A.vis(e) && getComputedStyle(e).cursor === 'pointer' && !A.isFocusable(e) && !e.closest(A.FOCUSABLE) && !e.closest('label') && !(e.parentElement && getComputedStyle(e.parentElement).cursor === 'pointer'))
      .map(A.describe).slice(0, 40);
    out.langParts = [...document.querySelectorAll('[lang]')].map(e => ({ lang: e.getAttribute('lang'), text: A.text(e, 60), sel: A.sel(e) }));
    out.ariaHiddenFocusable = [...document.querySelectorAll('[aria-hidden=true]')].flatMap(h => [...h.querySelectorAll(A.FOCUSABLE)].filter(A.isFocusable).map(A.describe));
    out.liveRegions = [...document.querySelectorAll('[aria-live],[role=status],[role=alert],[role=log],output')].map(e => ({ live: e.getAttribute('aria-live'), role: e.getAttribute('role'), text: A.text(e, 100), sel: A.sel(e) }));
    out.tables = [...document.querySelectorAll('table,[role=table],[role=grid]')].map(t => ({ caption: t.caption ? A.text(t.caption) : null, ths: t.querySelectorAll('th').length, scope: t.querySelectorAll('th[scope]').length, sel: A.sel(t) }));
    out.lists = { ul: document.querySelectorAll('ul').length, ol: document.querySelectorAll('ol').length, roleListOnUl: document.querySelectorAll('ul[role=list],ol[role=list]').length };
    out.autoplay = [...document.querySelectorAll('video[autoplay],audio[autoplay],marquee,blink')].map(A.describe);
    out.metaRefresh = [...document.querySelectorAll('meta[http-equiv=refresh]')].map(m => m.content);
    out.viewport = (document.querySelector('meta[name=viewport]') || {}).content || null;
    return out;
  };

  // --- focus appearance helpers
  A.focusStyle = (el) => {
    const cs = getComputedStyle(el);
    return {
      outline: `${cs.outlineStyle} ${cs.outlineWidth} ${cs.outlineColor}`, outlineOffset: cs.outlineOffset,
      boxShadow: cs.boxShadow, border: `${cs.borderTopWidth} ${cs.borderTopStyle} ${cs.borderTopColor}`,
      bg: cs.backgroundColor, color: cs.color, textDecoration: cs.textDecorationLine,
    };
  };

  // Is the element (partly) covered by something else? Checks a 5x3 grid of points.
  A.obscured = (el) => {
    const r = el.getBoundingClientRect();
    const vw = innerWidth, vh = innerHeight;
    let total = 0, covered = 0; const coverers = new Set();
    for (const fx of [0.1, 0.3, 0.5, 0.7, 0.9]) for (const fy of [0.2, 0.5, 0.8]) {
      const x = r.left + r.width * fx, y = r.top + r.height * fy;
      if (x < 0 || y < 0 || x >= vw || y >= vh) { total++; covered++; coverers.add('(offscreen)'); continue; }
      total++;
      const top = document.elementFromPoint(x, y);
      if (top && top !== el && !el.contains(top) && !top.contains(el)) { covered++; coverers.add(A.sel(top)); }
    }
    return { ratio: total ? covered / total : 0, by: [...coverers].slice(0, 3) };
  };

  // --- target size (2.5.8) per spec: undersized targets need a 24px circle free of other targets/circles
  A.targets = () => {
    const els = [...document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,summary,[role=button],[role=link],[role=checkbox],[role=radio],[role=tab],[role=menuitem],[tabindex]:not([tabindex="-1"])')]
      .filter(e => A.vis(e) && !e.disabled);
    const rects = els.map(e => e.getBoundingClientRect());
    const res = [];
    els.forEach((e, i) => {
      const r = rects[i];
      if (r.width >= 24 && r.height >= 24) return;
      // inline exception: link inside a sentence
      const p = e.parentElement;
      const inline = e.tagName === 'A' && getComputedStyle(e).display === 'inline' && p && [...p.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 0);
      const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
      let conflict = null;
      els.forEach((o, j) => {
        if (i === j || conflict || o.contains(e) || e.contains(o)) return;
        const q = rects[j];
        // distance from circle center to rect q
        const dx = Math.max(q.left - cx, 0, cx - q.right), dy = Math.max(q.top - cy, 0, cy - q.bottom);
        if (Math.hypot(dx, dy) < 12) { conflict = A.sel(o); return; }
        if (q.width < 24 || q.height < 24) {
          const ox = q.left + q.width / 2, oy = q.top + q.height / 2;
          if (Math.hypot(ox - cx, oy - cy) < 24) conflict = A.sel(o) + ' (circle)';
        }
      });
      res.push({ ...A.describe(e), inline, conflict, pass: inline || !conflict });
    });
    return res;
  };

  // --- reflow: elements extending beyond the viewport width
  A.reflow = () => {
    const vw = document.documentElement.clientWidth;
    const sw = document.documentElement.scrollWidth;
    const offenders = [...document.querySelectorAll('body *')].filter(e => {
      if (!A.vis(e)) return false;
      const r = e.getBoundingClientRect();
      return r.right > vw + 1 && r.width > 0;
    });
    // keep outermost offenders only
    const outer = offenders.filter(e => !offenders.some(o => o !== e && o.contains(e)));
    return { clientWidth: vw, scrollWidth: sw, horizontalScroll: sw > vw + 1, offenders: outer.slice(0, 25).map(A.describe) };
  };

  // --- clipping: text cut off by overflow hidden/clip or ellipsis
  A.clipping = () => {
    const res = [];
    document.querySelectorAll('body *').forEach(e => {
      if (!A.vis(e)) return;
      const cs = getComputedStyle(e);
      const hidesX = ['hidden', 'clip'].includes(cs.overflowX), hidesY = ['hidden', 'clip'].includes(cs.overflowY);
      const hasText = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) || e.querySelector('*') && A.text(e).length > 0;
      if (!hasText) return;
      const clipX = hidesX && e.scrollWidth > e.clientWidth + 1;
      const clipY = hidesY && e.scrollHeight > e.clientHeight + 1;
      const ell = cs.textOverflow === 'ellipsis' && e.scrollWidth > e.clientWidth + 1;
      const clampY = cs.webkitLineClamp && cs.webkitLineClamp !== 'none' && e.scrollHeight > e.clientHeight + 1;
      if (clipX || clipY || ell || clampY) res.push({ ...A.describe(e), clipX, clipY, ellipsis: ell, lineClamp: !!clampY, scroll: [e.scrollWidth, e.scrollHeight], client: [e.clientWidth, e.clientHeight] });
    });
    return res.filter(x => !(x.cls || '').includes('sr-only')).slice(0, 40);
  };

  A.textSpacingCSS = `* { line-height: 1.5 !important; letter-spacing: 0.12em !important; word-spacing: 0.16em !important; } p { margin-bottom: 2em !important; }`;

  // --- colour arithmetic. Computed styles may be oklch()/lab()/color() (Tailwind 4); a 1x1 canvas converts any
  // CSS colour the browser understands to sRGB bytes, so no colour-space maths is needed here.
  A.rgba = (css) => {
    const c = A._cx || (A._cx = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true }));
    c.clearRect(0, 0, 1, 1); c.fillStyle = 'rgba(0,0,0,0)'; c.fillStyle = css || 'rgba(0,0,0,0)'; c.fillRect(0, 0, 1, 1);
    const d = c.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255];
  };
  A.over = (top, base) => [0, 1, 2].map(i => top[i] * top[3] + base[i] * (1 - top[3]));
  A.lum = (rgb) => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2]); };
  A.ratio = (a, b) => { const x = A.lum(a), y = A.lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  A.hex = (rgb) => '#' + rgb.slice(0, 3).map(v => Math.round(v).toString(16).padStart(2, '0')).join('').toUpperCase();
  // effective background behind an element: composite the ancestor background colours over white
  A.effectiveBg = (el) => {
    const layers = []; let e = el;
    while (e && e.nodeType === 1) { const c = A.rgba(getComputedStyle(e).backgroundColor); if (c[3] > 0) { layers.push(c); if (c[3] >= 1) break; } e = e.parentElement; }
    return layers.reverse().reduce((base, l) => A.over(l, base), [255, 255, 255]);
  };
  const sides = ['Top', 'Right', 'Bottom', 'Left'];
  const visibleBorder = (cs) => sides.map(s => ({ s, w: parseFloat(cs['border' + s + 'Width']), st: cs['border' + s + 'Style'], c: cs['border' + s + 'Color'] }))
    .filter(b => b.st !== 'none' && b.st !== 'hidden' && b.w > 0);

  // --- 1.4.11 boundaries of form fields (axe does not test non-text contrast). Blurs the focused element first:
  // an autofocused field shows its focus border and would hide the resting state (seen on a sign-in form).
  A.fieldBorders = () => {
    if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
    const out = [];
    const measure = (el, kind, target) => {
      const cs = getComputedStyle(target);
      const parentBg = A.effectiveBg(target.parentElement || target);
      const own = A.rgba(cs.backgroundColor); const fieldBg = own[3] > 0 ? A.over(own, parentBg) : parentBg;
      const borders = visibleBorder(cs);
      const best = borders.map(b => A.ratio(A.over(A.rgba(b.c), parentBg), parentBg)).reduce((m, r) => Math.max(m, r), 0);
      const bgRatio = A.ratio(fieldBg, parentBg);
      const border = borders[0] ? A.hex(A.over(A.rgba(borders[0].c), parentBg)) : null;
      out.push({ ...A.describe(el), kind, border, borderRatio: +best.toFixed(2), background: A.hex(fieldBg), parentBackground: A.hex(parentBg),
        backgroundRatio: +bgRatio.toFixed(2), pass: best >= 3 || bgRatio >= 3, note: borders.length ? '' : 'no border' });
    };
    document.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=submit]):not([type=button]):not([type=reset]):not([type=image]):not([type=file]):not([type=range]):not([type=color]),select,textarea')
      .forEach(el => { if (A.vis(el)) measure(el, el.tagName.toLowerCase() + (el.type ? ':' + el.type : ''), el); });
    // custom checkbox/radio: native input visually hidden, a bordered box/circle drawn next to it inside the label
    document.querySelectorAll('input[type=checkbox],input[type=radio]').forEach(inp => {
      const r = inp.getBoundingClientRect(); const cs = getComputedStyle(inp);
      const hidden = r.width <= 2 || r.height <= 2 || cs.opacity === '0' || cs.clipPath !== 'none' || cs.clip !== 'auto';
      if (!hidden) return;                       // native control drawn by the browser — judged visually
      const host = inp.closest('label') || inp.parentElement;
      const box = host && [...host.querySelectorAll('*')].find(e => { const b = e.getBoundingClientRect(); return e !== inp && A.vis(e) && b.width >= 10 && b.width <= 32 && b.height >= 10 && b.height <= 32 && visibleBorder(getComputedStyle(e)).length; });
      if (box) measure(inp, 'custom ' + inp.type + (inp.checked ? ' (checked)' : ''), box);
    });
    return out;
  };

  // --- state indicators: does the visual difference between a stateful element and its stateless peer survive
  // forced colours (Windows contrast themes, EN 301 549 11.7)? A descendant counts only if it can render in that
  // mode: border, outline, own text, media, or a background that differs from what is behind it — a pure
  // background dot or tint disappears, which is exactly how the selected-radio dot and the current-nav tint vanish.
  A.renders = (e) => {
    if (!A.vis(e)) return false;
    const cs = getComputedStyle(e);
    if (visibleBorder(cs).length || (cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0)) return true;
    if ([...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) return true;
    if (/^(svg|img|canvas|video|picture)$/i.test(e.tagName)) return true;
    const bg = A.rgba(cs.backgroundColor);
    return bg[3] > 0 && A.ratio(A.over(bg, A.effectiveBg(e.parentElement || e)), A.effectiveBg(e.parentElement || e)) > 1.1;
  };
  A.sig = (el) => {
    const parts = [];
    const walk = (e, d) => {
      if (d > 5) return;
      if (A.renders(e)) {
        const cs = getComputedStyle(e);
        parts.push([d, e.tagName, A.hex(A.rgba(cs.color)), A.hex(A.over(A.rgba(cs.backgroundColor), A.effectiveBg(e.parentElement || e))), cs.fontWeight, cs.fontStyle,
          cs.textDecorationLine, visibleBorder(cs).map(b => b.s + b.st + b.w + A.hex(A.rgba(b.c))).join(','), cs.outlineStyle + cs.outlineWidth].join(';'));
      }
      [...e.children].forEach(c => walk(c, d + 1));
    };
    walk(el, 0);
    return parts.join('\n');
  };
  // pairs of (element with a state, peer of the same kind without it); marks them with data-a11y-pair="<i>-s|p"
  A.statePairs = () => {
    const pairs = [];
    const add = (kind, s, p) => { if (s && p && A.vis(s) && A.vis(p)) { const i = pairs.length; s.setAttribute('data-a11y-pair', i + '-s'); p.setAttribute('data-a11y-pair', i + '-p'); pairs.push({ i, kind, state: A.describe(s), peer: A.describe(p) }); } };
    // current page in navigation: aria-current, or a link to the current path (styled by class only)
    document.querySelectorAll('nav').forEach(nav => {
      const links = [...nav.querySelectorAll('a[href]')].filter(A.vis);
      const here = links.find(a => a.getAttribute('aria-current')) || links.find(a => { try { return new URL(a.href).pathname === location.pathname && a.getAttribute('href') !== '#'; } catch (e) { return false; } });
      if (here) add('current page' + (here.getAttribute('aria-current') ? '' : ' (class only)'), here, links.find(a => a !== here && a.parentElement && here.parentElement && a.parentElement.tagName === here.parentElement.tagName && a.getAttribute('href') !== '#'));
    });
    // checked radio/checkbox: compare the labels (custom cards draw the state on the label)
    const groups = {};
    document.querySelectorAll('input[type=radio],input[type=checkbox]').forEach(i => { (groups[i.type + ':' + (i.name || i.id)] = groups[i.type + ':' + (i.name || i.id)] || []).push(i); });
    Object.entries(groups).forEach(([k, list]) => {
      const on = list.find(i => i.checked), off = list.find(i => !i.checked);
      if (on && off) add('checked ' + k.split(':')[0], on.closest('label') || on, off.closest('label') || off);
    });
    // selected tab/option
    document.querySelectorAll('[role=tablist],[role=listbox]').forEach(g => {
      const on = g.querySelector('[aria-selected=true]'), off = g.querySelector('[aria-selected=false]');
      add('selected ' + (g.getAttribute('role') === 'tablist' ? 'tab' : 'option'), on, off);
    });
    return pairs;
  };
  A.pairSigs = () => [...document.querySelectorAll('[data-a11y-pair]')].reduce((m, e) => { m[e.getAttribute('data-a11y-pair')] = A.sig(e); return m; }, {});

  window.__a11y = A;
})();
