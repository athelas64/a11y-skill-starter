// Injected into every frame (context.addInitScript) when capturing screenshots for PUBLIC outputs (e.g. a GitHub
// mirror): blurs personal data of the test account wherever it renders — text nodes, input values, placeholders,
// also text that appears later (MutationObserver). The pattern comes from window.__A11Y_REDACT (a regex source,
// set from the A11Y_REDACT environment variable by shots_lib.cjs), e.g.  A11Y_REDACT='jan\.novak@example\.com|Ján Novák'
(() => {
  const src = window.__A11Y_REDACT;
  if (!src) return;
  const RX = new RegExp('(' + src + ')', 'i');
  const blurText = (node) => {
    const t = node.nodeValue;
    if (!t || !RX.test(t) || !node.parentNode || (node.parentNode.dataset && node.parentNode.dataset.a11yRedacted)) return;
    const frag = document.createDocumentFragment();
    t.split(RX).forEach((p, i) => {
      if (!p) return;
      if (i % 2 === 1) { const s = document.createElement('span'); s.textContent = p; s.dataset.a11yRedacted = '1'; s.style.cssText = 'filter:blur(5px)!important;'; frag.appendChild(s); }
      else frag.appendChild(document.createTextNode(p));
    });
    node.parentNode.replaceChild(frag, node);
  };
  const scan = (root) => {
    if (!root) return;
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); const nodes = [];
    while (w.nextNode()) nodes.push(w.currentNode);
    nodes.forEach(blurText);
    (root.querySelectorAll ? root.querySelectorAll('input,textarea') : []).forEach(i => {
      if (RX.test(i.value || '') || RX.test(i.placeholder || '')) i.style.setProperty('filter', 'blur(4px)', 'important');
    });
  };
  const start = () => {
    scan(document.body);
    new MutationObserver(ms => ms.forEach(m => {
      m.addedNodes.forEach(n => (n.nodeType === 3 ? blurText(n) : scan(n)));
      if (m.type === 'characterData') blurText(m.target);
    })).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
    document.addEventListener('input', e => { if (RX.test(e.target.value || '')) e.target.style.setProperty('filter', 'blur(4px)', 'important'); }, true);
  };
  if (document.body) start(); else document.addEventListener('DOMContentLoaded', start);
})();
