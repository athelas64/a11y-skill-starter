// Scripted interaction checks (Node side, Playwright page). Called by audit.cjs as the `interact` check.
//   disclosures  click each toggle-like button in a sandbox: what became visible/hidden, aria-expanded / aria-controls,
//                Escape and focus return for popups, full modal-dialog checks for dialogs
//   skipLink     first Tab stop is an in-page link: Enter moves focus to the target, next Tab goes into it; repeated
//                use (fragment already in the URL) and after back-navigation (client-side routers)
//   cookie       consent banner: keyboard reachable, dismissable, reject honoured (cookies/localStorage), remembered
//   keyHandlers  document/window key listeners → prompt for the 2.1.4 single-key shortcut test
// Safety: every non-GET request is aborted while these run, and buttons whose name sounds destructive or outward
// even without a request (delete, send, sign, pay, save, log out, download, share) are never clicked. Each candidate starts from a fresh load.
'use strict';

const DANGER = /(zmaz|odstr|vymaz|delet|remov|odosl|\bsend\b|submit|podpísať|podpíš|\bsign\b|zaplat|\bpay\b|kúpiť|\bbuy\b|objedn|\border\b|odhlás|log ?out|sign out|ulož|\bsave\b|stiahn|download|\bshare\b|zdieľ|löschen|senden|abmelden)/i;
const REJECT = /(odmiet|zamiet|nesúhlas|reject|decline|deny|iba nevyhnutn|len nevyhnutn|only (necessary|essential)|necessary only|essential only|ablehnen|nur notwendige|odmítnout)/i;
const ACCEPT = /(prijať|súhlas|accept|allow|agree|ok|rozumiem|got it|akzeptieren|přijmout)/i;
const SKIP_NAME = '(preskočiť|preskoč|prejsť na (hlavný )?obsah|na (hlavný )?obsah|skip|jump to (main )?content|zum (haupt)?inhalt|přeskočit|přejít na obsah)';
const TRACKING = /^(_ga|_gid|_gat|_gcl|_fbp|_fbc|fr|_hj|_clck|_clsk|_uet|IDE|NID|_pin|_tt|li_|bcookie|muc_ads|__utm|_ym|tk_|mp_|amplitude|ajs_)/;

async function blockWrites(page) {
  const handler = (route) => (['GET', 'HEAD', 'OPTIONS'].includes(route.request().method()) ? route.fallback() : route.abort());
  await page.route('**/*', handler);
  return () => page.unroute('**/*', handler).catch(() => {});
}

const inPage = {
  candidates: ([dangerSrc, max]) => {
    const A = window.__a11y; const danger = new RegExp(dangerSrc, 'i');
    const els = [...document.querySelectorAll('button,[role=button],input[type=button]')].filter(b => {
      if (!A.vis(b) || b.disabled || b.getAttribute('aria-disabled') === 'true') return false;
      const n = (A.name(b) || b.innerText || b.value || '').trim();
      if (danger.test(n)) return false;
      if (b.matches('button') && b.closest('form') && (b.getAttribute('type') || 'submit') === 'submit') return false;
      return true;
    });
    return els.slice(0, max).map(b => ({ sel: A.sel(b), name: A.name(b), expanded: b.getAttribute('aria-expanded'), controls: b.getAttribute('aria-controls'), haspopup: b.getAttribute('aria-haspopup') }));
  },
  visibleSet: () => {
    const A = window.__a11y;
    return [...document.querySelectorAll('[id],nav,ul,ol,menu,[role],dialog,section,aside,form,iframe,object,table,details,p,a[href],button,input,select,textarea')]
      .filter(e => A.vis(e) && !e.closest('[data-a11y-btn]')).map(e => A.sel(e));
  },
  describe: (sel) => { const e = document.querySelector(sel); return e ? window.__a11y.describe(e) : null; },
  state: (sel) => {
    const b = document.querySelector(sel); const a = document.activeElement;
    return { expanded: b && b.getAttribute('aria-expanded'), active: a && a !== document.body ? window.__a11y.sel(a) : 'BODY', activeName: a && window.__a11y.name(a), url: location.href };
  },
};

async function disclosures(page, gotoFresh, max) {
  const out = { tested: [], candidates: [] };
  const add = (check, criterion, cls, b, detail, extra = {}) => out.candidates.push({ check, criterion, cls, ...extra, sel: b.sel, name: b.name, detail });
  const list = await page.evaluate(inPage.candidates, [DANGER.source, max]);
  for (const b of list) {
    await gotoFresh();
    const ok = await page.evaluate((s) => { const e = document.querySelector(s); if (!e) return false; e.setAttribute('data-a11y-btn', '1'); return true; }, b.sel);
    if (!ok) continue;
    const before = new Set(await page.evaluate(inPage.visibleSet));
    const s0 = await page.evaluate(inPage.state, b.sel);
    await page.focus(b.sel).catch(() => {});
    await page.keyboard.press('Enter');
    await page.waitForTimeout(450);
    const s1 = await page.evaluate(inPage.state, b.sel).catch(() => ({ url: 'navigated' }));
    if (s1.url !== s0.url) { out.tested.push({ ...b, result: 'navigated', to: s1.url }); continue; }
    const after = new Set(await page.evaluate(inPage.visibleSet));
    const shown = [...after].filter(x => !before.has(x)), hidden = [...before].filter(x => !after.has(x));
    const rec = { ...b, shown: shown.slice(0, 8), hidden: hidden.slice(0, 8), expandedBefore: s0.expanded, expandedAfter: s1.expanded, focusAfter: s1.active };
    out.tested.push(rec);
    if (!shown.length && !hidden.length) {
      // nothing happened on Enter: does a mouse click do something? (custom role=button without key handling, 2.1.1)
      if (await page.evaluate((s) => !document.querySelector(s).matches('button,input'), b.sel).catch(() => false)) {
        await gotoFresh();
        const before2 = new Set(await page.evaluate(inPage.visibleSet));
        await page.click(b.sel, { timeout: 3000 }).catch(() => {}); await page.waitForTimeout(450);
        const after2 = await page.evaluate(inPage.visibleSet).catch(() => []);
        const changed = after2.filter(x => !before2.has(x)).length + [...before2].filter(x => !after2.includes(x)).length;
        rec.clickOnlyChange = changed;
        if (changed) add('toggle-not-keyboard', '2.1.1', 'failure', b, 'a mouse click opens/closes content, Enter on the focused control does nothing');
      }
      continue;
    }
    // what opened: a dialog, a popup (menu/listbox/positioned layer) or inline content
    const kind = await page.evaluate(([shownSels, btnSel]) => {
      const A = window.__a11y; const btn = document.querySelector(btnSel);
      const els = shownSels.map(s => document.querySelector(s)).filter(Boolean);
      const top = els.filter(e => !els.some(o => o !== e && o.contains(e)));
      const dlg = top.find(e => e.matches('dialog,[role=dialog],[role=alertdialog],[aria-modal=true]') || e.querySelector('dialog[open],[role=dialog],[role=alertdialog],[aria-modal=true]'));
      const big = top.find(e => { const cs = getComputedStyle(e); const r = e.getBoundingClientRect(); return cs.position === 'fixed' && r.width * r.height > innerWidth * innerHeight * 0.4; });
      if (dlg || big) { const d = dlg && !dlg.matches('dialog,[role=dialog],[role=alertdialog],[aria-modal=true]') ? dlg.querySelector('dialog[open],[role=dialog],[role=alertdialog],[aria-modal=true]') : (dlg || big); return { kind: 'dialog', sel: A.sel(d) }; }
      const pop = top.find(e => e.matches('[role=menu],[role=listbox],[role=tree],[role=grid]') || ['absolute', 'fixed'].includes(getComputedStyle(e).position)) || (btn && btn.hasAttribute('aria-haspopup') && top[0]);
      if (pop) return { kind: 'popup', sel: A.sel(pop) };
      return { kind: 'inline', sel: top[0] ? A.sel(top[0]) : null };
    }, [shown, b.sel]);
    rec.kind = kind.kind; rec.content = kind.sel;
    if (kind.kind !== 'dialog') {
      if (b.expanded === null && s1.expanded === null) add('disclosure-no-expanded', '4.1.2', 'failure', b, `activating it ${shown.length ? 'shows' : 'hides'} content (${(shown[0] || hidden[0])}) but the button has no aria-expanded`);
      else if (s0.expanded === s1.expanded) add('disclosure-expanded-stale', '4.1.2', 'failure', b, `content ${shown.length ? 'appeared' : 'disappeared'} but aria-expanded stayed „${s1.expanded}“`);
      if (b.controls && !(await page.evaluate((id) => !!document.getElementById(id), b.controls))) add('disclosure-controls-missing', '4.1.2', 'failure', b, `aria-controls="${b.controls}" points to no element`);
    }
    if (kind.kind === 'popup' && shown.length) {
      // move into the popup, then Escape: closed? focus back on the trigger?
      await page.keyboard.press('Tab'); await page.waitForTimeout(150);
      const inside = await page.evaluate((c) => { const box = c && document.querySelector(c); return !!(box && box.contains(document.activeElement)); }, kind.sel);
      await page.keyboard.press('Escape'); await page.waitForTimeout(350);
      const esc = await page.evaluate(([c, btnSel]) => { const box = c && document.querySelector(c); const a = document.activeElement;
        return { open: !!(box && window.__a11y.vis(box)), active: a && a !== document.body ? window.__a11y.sel(a) : 'BODY', onTrigger: a === document.querySelector(btnSel) }; }, [kind.sel, b.sel]);
      rec.escape = { focusWasInside: inside, ...esc };
      if (esc.open) add('popup-escape-not-closing', '—', 'best-practice', b, 'Escape does not close the menu/popup (APG pattern; failure only for dialogs and 1.4.13 content)');
      else if (esc.active === 'BODY') add('escape-focus-lost', '2.4.3', 'failure', b, `Escape ${inside ? 'inside the popup ' : ''}closes it but focus drops to <body> instead of returning to the trigger`);
      else if (!esc.onTrigger && inside) add('escape-focus-elsewhere', '2.4.3', 'failure', b, `after Escape focus is on ${esc.active}, not on the trigger`);
    }
    if (kind.kind === 'dialog') {
      const d = await dialogChecks(page, kind.sel, b.sel);
      rec.dialog = d.facts;
      d.problems.forEach(p => add(p.check, p.criterion, p.cls, b, p.detail));
    }
  }
  return out;
}

async function dialogChecks(page, dlgSel, triggerSel) {
  const problems = []; const P = (check, criterion, cls, detail) => problems.push({ check, criterion, cls, detail });
  const facts = await page.evaluate(([d, t]) => {
    const A = window.__a11y; const dlg = document.querySelector(d); const a = document.activeElement;
    const others = [...document.body.children].filter(e => !e.contains(dlg) && A.vis(e));
    return { role: A.role(dlg), name: A.name(dlg), modal: dlg.getAttribute('aria-modal'), nativeModal: dlg.matches('dialog:modal'),
      focusInside: dlg.contains(a), active: a && a !== document.body ? A.sel(a) : 'BODY',
      backgroundInert: others.length ? others.every(e => e.inert || e.getAttribute('aria-hidden') === 'true' || e.closest('[inert],[aria-hidden=true]')) : true };
  }, [dlgSel, triggerSel]);
  if (!/dialog/.test(facts.role || '')) P('dialog-no-role', '4.1.2', 'failure', `opened layer has role „${facts.role || 'none'}“, not dialog`);
  else if (!facts.name) P('dialog-no-name', '4.1.2', 'failure', 'dialog has no accessible name');
  if (!facts.nativeModal && facts.modal !== 'true' && !facts.backgroundInert) P('dialog-not-modal', '4.1.2', 'failure', 'background stays available to assistive technologies (no aria-modal, not inert, not a modal <dialog>)');
  if (!facts.focusInside) P('dialog-focus-not-moved', '2.4.3', 'failure', `focus stays at ${facts.active} after the dialog opens`);
  const trail = [];
  for (let i = 0; i < 15; i++) { await page.keyboard.press('Tab'); await page.waitForTimeout(60); trail.push(await page.evaluate((d) => { const dlg = document.querySelector(d); const a = document.activeElement; return { inside: !!(dlg && dlg.contains(a)), iframe: a && a.tagName === 'IFRAME', sel: a && a !== document.body ? window.__a11y.sel(a) : 'BODY' }; }, dlgSel)); }
  facts.tabTrail = trail.map(t => t.sel).slice(0, 15);
  const escaped = trail.filter(t => !t.inside && t.sel !== 'BODY');
  if (escaped.length) P('dialog-focus-escapes', '2.4.3', 'failure', `Tab leaves the dialog to ${escaped[0].sel}`);
  await page.focus(dlgSel).catch(() => {});
  const inner = await page.evaluate((d) => { const f = document.querySelector(d).querySelector('a[href],button,input,select,textarea,[tabindex]:not([tabindex="-1"])'); if (f) { f.focus(); return true; } return false; }, dlgSel);
  await page.keyboard.press('Escape'); await page.waitForTimeout(400);
  const after = await page.evaluate(([d, t]) => { const dlg = document.querySelector(d); const a = document.activeElement; return { open: !!(dlg && window.__a11y.vis(dlg)), onTrigger: a === document.querySelector(t), active: a && a !== document.body ? window.__a11y.sel(a) : 'BODY' }; }, [dlgSel, triggerSel]);
  facts.escape = { fromInside: inner, ...after };
  // house rule since 2026-11-23: a recommendation (ARIA APG) — 2.1.2 fails only when no keyboard route (close button, choice) leaves the dialog
  if (after.open) P('dialog-escape-not-closing', '—', 'best-practice', 'Escape does not close the dialog (house rule: best practice, ARIA APG); 2.1.2 only if no close button or choice leaves it with Tab + Enter');
  else if (!after.onTrigger) P('dialog-focus-not-returned', '2.4.3', 'failure', `after closing, focus is on ${after.active}, not on the button that opened it`);
  return { facts, problems };
}

async function skipLink(page, gotoFresh) {
  await gotoFresh();
  const res = { uses: [] };
  await page.keyboard.press('Tab');
  const first = await page.evaluate((re) => { const a = document.activeElement; if (!a || !a.matches('a[href^="#"]') || !new RegExp(re, 'i').test(window.__a11y.name(a) || a.textContent)) return null; const r = a.getBoundingClientRect();
    return { sel: window.__a11y.sel(a), name: window.__a11y.name(a), target: decodeURIComponent(a.getAttribute('href').slice(1)), visibleWhenFocused: r.width > 2 && r.height > 2 && window.__a11y.vis(a) }; }, SKIP_NAME);
  if (!first) { res.present = false; return { res, candidates: [] }; }
  res.present = true; res.link = first;
  const candidates = [];
  const use = async (label) => {
    await page.evaluate((s) => document.querySelector(s).focus(), first.sel);
    await page.keyboard.press('Enter'); await page.waitForTimeout(900);
    const at = await page.evaluate((t) => { const tgt = document.getElementById(t); const a = document.activeElement; return { onTarget: !!(tgt && (a === tgt || tgt.contains(a))), active: a && a !== document.body ? window.__a11y.sel(a) : 'BODY' }; }, first.target);
    await page.keyboard.press('Tab'); await page.waitForTimeout(100);
    const next = await page.evaluate((t) => { const tgt = document.getElementById(t); const a = document.activeElement; return { inside: !!(tgt && tgt.contains(a)), sel: a && a !== document.body ? window.__a11y.sel(a) : 'BODY', name: a && window.__a11y.name(a) }; }, first.target);
    res.uses.push({ label, ...at, next });
    return at.onTarget || next.inside;
  };
  if (!first.visibleWhenFocused) candidates.push({ check: 'skip-link-invisible', criterion: '2.4.7', cls: 'failure', sel: first.sel, detail: 'the skip link stays invisible when focused' });
  const ok1 = await use('first use');
  const ok2 = await use('second use (fragment in URL)');
  // back-navigation: client-side routers re-render cached pages (Turbo)
  const navLink = await page.evaluate(() => { const a = [...document.querySelectorAll('nav a[href]')].find(x => { try { const u = new URL(x.href); return u.origin === location.origin && u.pathname !== location.pathname && window.__a11y.vis(x); } catch (e) { return false; } }); return a ? window.__a11y.sel(a) : null; });
  let ok3 = null;
  if (navLink) {
    await page.click(navLink).catch(() => {}); await page.waitForTimeout(1200);
    await page.goBack().catch(() => {}); await page.waitForTimeout(1500);
    await page.addScriptTag({ path: require('path').join(__dirname, 'inpage.js') }).catch(() => {});
    const still = await page.evaluate((s) => !!document.querySelector(s), first.sel);
    if (still) ok3 = await use('after back-navigation');
  }
  if (!ok1) candidates.push({ check: 'skip-link-no-focus', criterion: '2.4.1', cls: 'failure', sel: first.sel, detail: 'Enter on the skip link does not move focus into its target' });
  else if (!ok2 || ok3 === false) candidates.push({ check: 'skip-link-unreliable', criterion: '2.4.1', cls: 'failure', sel: first.sel, detail: `the skip link fails on ${!ok2 ? 'repeated use' : 'a page reached by back-navigation'}` });
  return { res, candidates };
}

// Some consent libraries hide the banner from automated browsers (vanilla-cookieconsent `hideFromBots`, true by
// default, checks navigator.webdriver) — the check would then see no banner at all. Unmask the flag for this context
// before the fresh load (an audited site, 2026-10-05: the banner existed but every harness state missed it).
const UNMASK_WEBDRIVER = () => { try { Object.defineProperty(Navigator.prototype, 'webdriver', { get: () => false, configurable: true }); } catch (e) { } };

async function cookieBanner(page, gotoFresh) {
  await page.context().addInitScript(UNMASK_WEBDRIVER).catch(() => {});
  await page.context().clearCookies(); await gotoFresh();
  const find = () => page.evaluate(() => {
    const A = window.__a11y;
    const cand = [...document.querySelectorAll('body *')].filter(e => { if (!A.vis(e)) return false; const cs = getComputedStyle(e); return ['fixed', 'sticky'].includes(cs.position) || (e.matches('dialog,[role=dialog],[role=alertdialog],[aria-modal=true]')); })
      .filter(e => /cookie|súbor(y|ov)? cookie|sušenk|tracking|souhlas|consent/i.test(e.innerText || '') && e.querySelector('button,a[href],[role=button]'));
    const top = cand.filter(e => !cand.some(o => o !== e && o.contains(e)))[0];
    if (!top) return null;
    const r = top.getBoundingClientRect();
    return { sel: A.sel(top), role: A.role(top), name: A.name(top), coverage: +((r.width * r.height) / (innerWidth * innerHeight)).toFixed(2),
      buttons: [...top.querySelectorAll('button,a[href],[role=button]')].filter(A.vis).map(b => ({ sel: A.sel(b), name: (A.name(b) || A.text(b)).trim() })) };
  });
  const banner = await find();
  if (!banner) return { res: { present: false }, candidates: [] };
  const res = { present: true, banner }; const candidates = [];
  const C = (check, criterion, cls, detail) => candidates.push({ check, criterion, cls, sel: banner.sel, detail });
  const store = () => page.evaluate(() => ({ cookies: document.cookie.split(';').map(c => c.split('=')[0].trim()).filter(Boolean), local: Object.keys(localStorage || {}) }));
  res.before = await store();
  const ctxCookies = async () => (await page.context().cookies()).map(c => c.name);
  res.beforeAll = await ctxCookies();
  const preConsent = res.beforeAll.filter(n => TRACKING.test(n));
  if (preConsent.length) C('cookies-before-consent', '—', 'other-legal', `tracking cookies set before any choice: ${preConsent.join(', ')}`);
  // keyboard reach
  await page.evaluate(() => { document.activeElement && document.activeElement.blur(); window.scrollTo(0, 0); });
  let reached = 0;
  for (let i = 1; i <= 60; i++) { await page.keyboard.press('Tab'); if (await page.evaluate((s) => { const b = document.querySelector(s); return !!(b && b.contains(document.activeElement)); }, banner.sel)) { reached = i; break; } }
  res.tabStopsToBanner = reached;
  if (!reached) C('cookie-not-keyboard', '2.1.1', 'failure', 'the consent banner cannot be reached with Tab within 60 stops');
  else if (reached > 15) C('cookie-late-in-focus-order', '2.4.3', 'best-practice', `the banner is reached only after ${reached} Tab stops while it covers the page`);
  const reject = banner.buttons.find(b => REJECT.test(b.name));
  const accept = banner.buttons.find(b => ACCEPT.test(b.name));
  if (!reject) C('cookie-no-reject', '—', 'other-legal', `no reject / necessary-only option on the first layer (buttons: ${banner.buttons.map(b => b.name).join(', ')})`);
  const choice = reject || banner.buttons.find(b => /zavr|close|×|x/i.test(b.name));
  if (!choice) return { res, candidates };
  await page.focus(choice.sel).catch(() => {}); await page.keyboard.press('Enter'); await page.waitForTimeout(800);
  res.dismissedWith = choice.name;
  res.afterDismiss = { visible: await page.evaluate((s) => { const e = document.querySelector(s); return !!(e && window.__a11y.vis(e)); }, banner.sel), focus: await page.evaluate(() => { const a = document.activeElement; return a && a !== document.body ? window.__a11y.sel(a) : 'BODY'; }) };
  if (res.afterDismiss.visible) C('cookie-not-dismissable', '—', 'functional', `„${choice.name}“ does not close the banner (keyboard Enter)`);
  if (res.afterDismiss.focus === 'BODY') {
    // A banner shown on page load has no opener to return to: focus on <body> is acceptable when the next Tab reaches
    // the start of the page (skip link / first control). Only a different next stop is a 2.4.3 candidate.
    await page.keyboard.press('Tab'); await page.waitForTimeout(150);
    const nxt = await page.evaluate(() => { const A = window.__a11y; const a = document.activeElement;
      const first = [...document.querySelectorAll('a[href],button,input,select,textarea,[tabindex]')].find(e => e.tabIndex >= 0 && !e.disabled && A.vis(e) && !e.closest('[aria-modal=true],dialog,[role=dialog]'));
      return { next: a && a !== document.body ? A.sel(a) : 'BODY', first: first ? A.sel(first) : null, isFirst: !!(first && a === first) }; });
    res.afterDismiss.nextTab = nxt.next;
    if (nxt.isFirst) C('cookie-focus-to-start', '—', 'info', 'after the load-time banner closes, focus is on <body> and the next Tab reaches the first control of the page — no opener to return to; not a failure');
    else C('cookie-focus-lost', '2.4.3', 'failure', `after the banner closes, focus drops to <body> and the next Tab goes to ${nxt.next} (first control: ${nxt.first})`);
  }
  await page.waitForTimeout(1500);
  res.afterAll = await ctxCookies();
  if (reject) { const tracking = res.afterAll.filter(n => TRACKING.test(n)); if (tracking.length) C('cookie-reject-ignored', '—', 'other-legal', `after „${reject.name}“ tracking cookies are present: ${tracking.join(', ')}`); }
  await page.reload({ waitUntil: 'load' }).catch(() => {}); await page.waitForTimeout(1200);
  await page.addScriptTag({ path: require('path').join(__dirname, 'inpage.js') }).catch(() => {});
  const again = await find();
  res.reappearsAfterReload = !!again;
  if (again) C('cookie-choice-not-remembered', '—', 'functional', 'the banner comes back after reload — the choice is not stored');
  return { res, candidates };
}

async function keyHandlers(page) {
  const client = await page.context().newCDPSession(page);
  const types = {};
  for (const expr of ['window', 'document']) {
    const { result } = await client.send('Runtime.evaluate', { expression: expr });
    const { listeners } = await client.send('DOMDebugger.getEventListeners', { objectId: result.objectId });
    listeners.filter(l => /^key(down|up|press)$/.test(l.type)).forEach(l => { types[expr + ':' + l.type] = (types[expr + ':' + l.type] || 0) + 1; });
  }
  await client.detach();
  return types;
}

async function interactions(page, { gotoFresh, max = 15, skip = new Set() } = {}) {
  const unblock = await blockWrites(page);
  const result = { candidates: [] };
  try {
    if (!skip.has('disclosures')) { const d = await disclosures(page, gotoFresh, max); result.disclosures = d.tested; result.candidates.push(...d.candidates); }
    if (!skip.has('skiplink')) { const s = await skipLink(page, gotoFresh); result.skipLink = s.res; result.candidates.push(...s.candidates); }
    if (!skip.has('cookie')) { const c = await cookieBanner(page, gotoFresh); result.cookie = c.res; result.candidates.push(...c.candidates); }
    if (!skip.has('keys')) {
      await gotoFresh(); result.keyHandlers = await keyHandlers(page);
      if (Object.keys(result.keyHandlers).length) result.candidates.push({ check: 'key-handlers', criterion: '2.1.4', cls: 'info', sel: '', detail: `document-level key listeners: ${JSON.stringify(result.keyHandlers)} — test single-key shortcuts by hand` });
    }
  } finally { await unblock(); }
  return result;
}

module.exports = { interactions, dialogChecks, DANGER };
