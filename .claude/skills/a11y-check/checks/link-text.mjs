// Finds links whose text says nothing about where they lead. Screen reader users often read links as a list.
// The type is "review": WCAG 2.4.4 also accepts a link that is clear from its own sentence, and only a person can tell.
export const name = 'link text';

const VAGUE = ['click here', 'here', 'more', 'read more', 'learn more', 'this link', 'link', 'details'];

export async function run(page) {
  const where = await page.evaluate((vague) => [...document.querySelectorAll('a[href]')]
    .filter((a) => vague.includes((a.getAttribute('aria-label') ?? a.textContent).trim().toLowerCase().replace(/[\s.…>»]+$/, '')))
    .map((a) => ({ html: a.outerHTML, note: `The text around it: "${a.parentElement.textContent.replace(/\s+/g, ' ').trim().slice(0, 150)}"` })), VAGUE);
  return where.length ? [{ id: 'vague-link', type: 'review', wcag: ['2.4.4'], where,
    title: 'The link text does not say where the link leads' }] : [];
}
