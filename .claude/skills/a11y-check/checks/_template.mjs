// Copy this file, give it a new name without the underscore (for example alt-filename.mjs) and change the three parts.
// The next run picks it up by itself. Files that start with an underscore are skipped.

// 1. The name shown in the report.
export const name = 'my check';

export async function run(page) {
  // 2. What to look for. This function runs inside the web page, so it can use document, as in the browser console.
  //    Return the elements that have the problem.
  const where = await page.evaluate(() => [...document.querySelectorAll('img')]
    .filter((img) => false /* your condition */)
    .map((img) => ({ html: img.outerHTML })));

  // 3. What to say about it.
  //    type: 'violation' = you are sure, 'review' = a person must decide, 'advice' = good practice outside WCAG.
  if (!where.length) return [];
  return [{ id: 'my-check', type: 'review', wcag: ['1.1.1'], title: 'Say what is wrong, in one sentence', where }];
}
