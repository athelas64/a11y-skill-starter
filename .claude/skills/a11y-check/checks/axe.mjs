// Runs axe-core, the open-source engine that many accessibility tools are built on.
import { AxeBuilder } from '@axe-core/playwright';

export const name = 'axe-core';

// axe marks its rules with tags such as "wcag143". This turns them into "1.4.3".
const criteria = (tags) => tags.map((t) => /^wcag(\d)(\d)(\d+)$/.exec(t)).filter(Boolean).map((m) => m.slice(1).join('.'));

const convert = (type) => (rule) => ({
  id: rule.id,
  type: type === 'violation' && !criteria(rule.tags).length ? 'advice' : type,
  title: rule.help,
  wcag: criteria(rule.tags),
  help: rule.helpUrl,
  where: rule.nodes.map((n) => ({ html: n.html, note: n.failureSummary?.replace(/\s*\n\s*/g, ' ') })),
});

export async function run(page) {
  const result = await new AxeBuilder({ page }).analyze();
  return [...result.violations.map(convert('violation')), ...result.incomplete.map(convert('review'))];
}
