# How to write a finding

A finding is for the person who will repair the page. They should understand it without opening another document.

## Order

Put the findings in this order:

- **High:** somebody cannot finish the task.
- **Medium:** somebody can finish it, but with much more effort.
- **Low:** it is annoying, and the task still works.

## Form

```markdown
## 1. The Book button does not work with the keyboard

**Severity:** High
**WCAG:** [2.1.1 Keyboard](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html) (Level A)
**W3C failure:** [F59](https://www.w3.org/WAI/WCAG22/Techniques/failures/F59)

**Problem:** "Book" is a `<div>` with a click handler. The Tab key skips it.

**Who is affected:** People who use a keyboard instead of a mouse cannot book a bike. Screen reader users are not told
that it is a button.

**Repair:** Use a real button: `<button type="submit">Book</button>`.

**Evidence:**

    <div class="button" onclick="…">Book</div>
```

## Check before you finish

- The title says what is wrong, not which rule was broken.
- "Who is affected" names people and what they cannot do.
- The repair would really remove the barrier and does not create a new one.
- The evidence is copied from the page.
