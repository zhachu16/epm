/**
 * Entries typed into a number cell, as in a spreadsheet: a plain number such as ``50.1``, or
 * a formula of numbers such as ``=20+30.1`` with + - * /, unary signs and parentheses. The
 * model stores numbers, so a formula is reduced to its value before it is saved.
 */

/** The value of an entry, or an error message. Blank entries are ``null``. */
export function evaluateEntry(text: string): { value: number | null } | { error: string } {
  let s = text.trim();
  if (s === "") return { value: null };
  if (s.startsWith("=")) s = s.slice(1);
  try {
    const value = parse(s);
    if (!Number.isFinite(value)) return { error: "the result is not a finite number" };
    // 15 significant digits, as a spreadsheet keeps: =0.05+0.04 is 0.09, not 0.09000000000000001
    return { value: Number(value.toPrecision(15)) };
  } catch (e) {
    return { error: (e as Error).message };
  }
}

/** Whether an entry is a formula rather than a plain number. */
export function isFormulaEntry(text: string): boolean {
  return text.trim().startsWith("=");
}

const NUMBER = /^(\d+\.?\d*|\.\d+)(e[+-]?\d+)?/i;

function parse(src: string): number {
  let pos = 0;
  const skip = () => {
    while (pos < src.length && /\s/.test(src[pos])) pos++;
  };
  const peek = () => {
    skip();
    return src[pos];
  };
  const fail = (): never => {
    throw new Error(pos >= src.length ? "the entry ends too early" : `unexpected "${src[pos]}"`);
  };

  // expr := term (("+" | "-") term)*; term := factor (("*" | "/") factor)*
  const expr = (): number => {
    let v = term();
    for (let c = peek(); c === "+" || c === "-"; c = peek()) {
      pos++;
      v = c === "+" ? v + term() : v - term();
    }
    return v;
  };
  const term = (): number => {
    let v = factor();
    for (let c = peek(); c === "*" || c === "/"; c = peek()) {
      pos++;
      v = c === "*" ? v * factor() : v / factor();
    }
    return v;
  };
  const factor = (): number => {
    const c = peek();
    if (c === "+" || c === "-") {
      pos++;
      const v = factor();
      return c === "-" ? -v : v;
    }
    if (c === "(") {
      pos++;
      const v = expr();
      if (peek() !== ")") fail();
      pos++;
      return v;
    }
    const m = NUMBER.exec(src.slice(pos));
    if (!m) return fail();
    pos += m[0].length;
    return Number(m[0]);
  };

  if (peek() === undefined) fail();
  const v = expr();
  if (peek() !== undefined) fail();
  return v;
}
