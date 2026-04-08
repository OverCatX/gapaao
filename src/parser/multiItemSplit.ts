/**
 * Split one user line into multiple "note + amount" segments for batch expense.
 * Used by MultiItemParser and ExpenseParser (to avoid swallowing a multi-item line as one transaction).
 */

/** Same token shape as ExpenseParser / MultiItemParser */
const ITEM_HEAD_RE = /^(.+?)\s+([\d,๐-๙][\d,๐-๙.]*(?:[kK]|\.-|-)?(?:\s*บาท)?)/u;

export function splitExpenseLineIntoItems(text: string): string[] {
  const lines = text
    .split(/\n+/)
    .map((l) => l.trim())
    .filter(Boolean);
  if (lines.length >= 2) return lines;

  const parts: string[] = [];
  let remaining = text.trim();

  while (remaining.length > 0) {
    const m = ITEM_HEAD_RE.exec(remaining);
    if (!m) {
      if (parts.length > 0) parts.push(remaining.trim());
      break;
    }
    parts.push(m[0].trim());
    remaining = remaining.slice(m[0].length).trim();
  }

  return parts.length >= 2 ? parts : [];
}
