# Answers: the barriers in broken.html

Try to find them yourself first. There are 12. The shipped checks find 7; the other 5 need a person or Claude.

| # | Barrier | WCAG | W3C failure | Found by |
|---|---|---|---|---|
| 1 | The page does not say which language it is in | 3.1.1 | – | axe-core |
| 2 | The bike picture has no `alt` attribute | 1.1.1 | F65 | axe-core |
| 3 | The note about returning bikes is too pale | 1.4.3 | – | axe-core |
| 4 | The Name field has text next to it, but no label in the code | 4.1.2, 1.3.1 | F68, F111 | axe-core |
| 5 | Book is a `<div>`, so the keyboard cannot reach it | 2.1.1, 4.1.2 | F59 | keyboard check |
| 6 | You cannot see which link or field has the keyboard focus | 2.4.7 | F78 | keyboard check (to review) |
| 7 | "Click here" stands alone and does not say where it leads | 2.4.4 | compare F63 | link text check (to review) |
| 8 | The map's alternative text is a file name | 1.1.1 | F30 | a person, or the check you write in the guide |
| 9 | Three headings are only big bold paragraphs | 1.3.1 | F2 | a person |
| 10 | Only the colour red marks the required field | 1.4.1 | F81 | a person |
| 11 | "Your bike is booked." appears, but a screen reader is not told | 4.1.3 | F103 | a person |
| 12 | The Name field has no `autocomplete` | 1.3.5 | – | a person |

A dash means that W3C describes no failure for exactly this case. The criterion still applies.
