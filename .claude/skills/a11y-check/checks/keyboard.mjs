// Presses Tab through the page like a person without a mouse, and looks for two barriers:
//   1. the focused element looks exactly the same as before, so you cannot see where you are;
//   2. something reacts to a click, but the Tab key never gets there.
export const name = 'keyboard';

const MAX_STOPS = 100;

export async function run(page) {
  // Remember what every element looks like before anything has focus.
  await page.evaluate(() => {
    const look = (el) => {
      const s = getComputedStyle(el);
      return [s.outlineStyle === 'none' ? '' : s.outline, s.boxShadow, s.border, s.backgroundColor, s.color, s.textDecoration].join('|');
    };
    const short = (el) => el.outerHTML.replace(/\s+/g, ' ').slice(0, 200);
    const before = new Map([...document.querySelectorAll('body *')].map((el) => [el, look(el)]));
    window.a11yCheck = { look, short, before, visited: new Set() };
  });

  const noFocus = [];
  for (let i = 0; i < MAX_STOPS; i++) {
    await page.keyboard.press('Tab');
    const stop = await page.evaluate(() => {
      const { look, short, before, visited } = window.a11yCheck;
      const el = document.activeElement;
      if (!el || el === document.body || visited.has(el)) return null;   // the end of the page, or the start again
      visited.add(el);
      return { html: short(el), changed: before.get(el) !== look(el) };
    });
    if (!stop) break;
    if (!stop.changed) noFocus.push({ html: stop.html });
  }

  const unreachable = await page.evaluate(() => {
    const { short, visited } = window.a11yCheck;
    const native = 'a[href], button, input, select, textarea, summary, label, [tabindex]';
    return [...document.querySelectorAll('[onclick]')].filter((el) => !visited.has(el) && !el.matches(native)
      && !el.querySelector(native)).map((el) => ({ html: short(el) }));
  });

  const findings = [];
  if (noFocus.length) {
    findings.push({ id: 'focus-not-visible', type: 'review', wcag: ['2.4.7'], where: noFocus,
      title: 'The element looks the same with and without keyboard focus' });
  }
  if (unreachable.length) {
    findings.push({ id: 'click-only', type: 'violation', wcag: ['2.1.1', '4.1.2'], where: unreachable,
      title: 'The element reacts to a click but cannot be reached with the keyboard' });
  }
  return findings;
}
