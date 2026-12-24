/* A bounded Python expression subset. The AST is data, never executable code. */

const UNKNOWN = Symbol('missing');
const INCOMPLETE = Symbol('incomplete collection');
const MAX_LENGTH = 8192,
  MAX_TOKENS = 512,
  MAX_DEPTH = 32;
const invalid = new Set(['__proto__', 'prototype', 'constructor']);
const error = (message, position, end = position + 1) => {
  const failure = Error(message + ' at column ' + (position + 1) + '.');
  failure.start = position;
  failure.end = end;
  throw failure;
};
function lex(text, { tolerant = false } = {}) {
  if (text.length > MAX_LENGTH) error('Query is too long', MAX_LENGTH);
  const tokens = [];
  const pattern =
    /\s+|(?:[a-zA-Z_]\w*)|(?:-?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)|(?:"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|==|!=|<=|>=|[<>()\[\],.]/y;
  let index = 0;
  while (index < text.length) {
    pattern.lastIndex = index;
    const match = pattern.exec(text);
    if (!match) {
      if (!tolerant) error('Unexpected character; use Python comparisons or text: for literal text', index);
      const start = index,
        quote = text[index];
      if (quote === '"' || quote === "'") {
        index++;
        while (index < text.length) {
          if (text[index] === '\\') {
            index += 2;
            continue;
          }
          if (text[index++] === quote) break;
        }
        tokens.push({ value: text.slice(start, index), start, end: Math.min(index, text.length), kind: 'string' });
      } else {
        index++;
        tokens.push({ value: quote, start, end: index, kind: 'invalid' });
      }
      continue;
    }
    const value = match[0];
    if (!/^\s/.test(value))
      tokens.push({
        value,
        start: index,
        end: pattern.lastIndex,
        kind: /^["']/.test(value)
          ? 'string'
          : /^[a-zA-Z_]/.test(value)
            ? 'identifier'
            : /^-?(?:\d|\.\d)/.test(value)
              ? 'number'
              : 'operator',
      });
    index = pattern.lastIndex;
    if (tokens.length > MAX_TOKENS) error('Too many query tokens', index);
  }
  tokens.push({ value: '', start: index, end: index });
  return tokens;
}
function literalString(raw, position) {
  const content = raw.slice(1, -1);
  return content.replace(/\\(u[0-9a-fA-F]{4}|["'\\nrtbf]|.)/g, (_, escape) => {
    if (escape[0] === 'u' && escape.length === 5) return String.fromCharCode(parseInt(escape.slice(1), 16));
    if (Object.hasOwn({ n: 1, r: 1, t: 1, b: 1, f: 1 }, escape))
      return { n: '\n', r: '\r', t: '\t', b: '\b', f: '\f' }[escape];
    if (['"', "'", '\\'].includes(escape)) return escape;
    error('Unsupported string escape', position);
  });
}
function parse(text, fields, vocabularies = {}) {
  const tokens = lex(text);
  let cursor = 0,
    depth = 0;
  const peek = () => tokens[cursor];
  const accept = (value) => (peek().value === value ? tokens[cursor++] : null);
  const expect = (value) => accept(value) || error('Expected ' + JSON.stringify(value), peek().start);
  function nested(fn) {
    if (++depth > MAX_DEPTH) error('Query nesting is too deep', peek().start);
    try {
      return fn();
    } finally {
      depth--;
    }
  }
  function identifier() {
    const token = peek();
    if (!/^[a-zA-Z_]\w*$/.test(token.value) || invalid.has(token.value) || token.value.startsWith('_'))
      error('Expected a public field or variable', token.start);
    cursor++;
    return token;
  }
  function primary() {
    const token = peek(),
      start = token.start;
    if (accept('(')) {
      const value = nested(or);
      expect(')');
      return value;
    }
    if (accept('[')) {
      const items = [];
      if (!accept(']')) {
        do {
          const item = nested(primary);
          if (item.kind !== 'literal' || Array.isArray(item.value))
            error('Lists may contain only scalar literal values', item.start);
          items.push(item.value);
        } while (accept(',') && peek().value !== ']');
        expect(']');
      }
      return { kind: 'literal', value: items, start };
    }
    if (/^["']/.test(token.value)) {
      cursor++;
      return { kind: 'literal', value: literalString(token.value, start), start };
    }
    if (/^-?(?:\d|\.\d)/.test(token.value)) {
      cursor++;
      const value = Number(token.value);
      if (!Number.isFinite(value) || Math.abs(value) > Number.MAX_SAFE_INTEGER)
        error('Number is out of range', start);
      return { kind: 'literal', value, start };
    }
    if (['True', 'False', 'None'].includes(token.value)) {
      cursor++;
      return { kind: 'literal', value: { True: true, False: false, None: null }[token.value], start };
    }
    const head = identifier().value;
    if (accept('(')) {
      if (head === 'exists' || head === 'missing') {
        const path = primary();
        if (path.kind !== 'path') error('Expected a field path', path.start);
        expect(')');
        return { kind: 'presence', op: head, path, start };
      }
      if (head === 'any') {
        const condition = nested(or);
        expect('for');
        const variable = identifier().value;
        expect('in');
        const collection = primary();
        if (collection.kind !== 'path') error('Expected a collection path', collection.start);
        expect(')');
        return { kind: 'any', condition, variable, collection, start };
      }
      error('Only exists, missing and any are supported', start);
    }
    const parts = [head];
    while (accept('.')) parts.push(identifier().value);
    return { kind: 'path', parts, start, end: tokens[cursor - 1].end };
  }
  function comparison() {
    const operands = [primary()],
      operators = [];
    while (['==', '!=', '<', '<=', '>', '>=', 'in', 'not'].includes(peek().value)) {
      const token = tokens[cursor++];
      let op = token.value;
      if (op === 'not') {
        expect('in');
        op = 'not in';
      }
      if (operators.length)
        error('Chained comparisons are unsupported; join separate comparisons with and', token.start, token.end);
      operators.push(op);
      operands.push(primary());
    }
    if (!operators.length) return operands[0];
    const comparisons = operators.map((op, i) => ({
      kind: 'compare',
      op,
      left: operands[i],
      right: operands[i + 1],
      start: operands[i].start,
    }));
    return comparisons.length === 1
      ? comparisons[0]
      : { kind: 'and', children: comparisons, start: operands[0].start };
  }
  function not() {
    if (accept('not')) return { kind: 'not', child: nested(not), start: tokens[cursor - 1].start };
    return comparison();
  }
  function and() {
    const children = [not()];
    while (accept('and')) children.push(not());
    return children.length === 1 ? children[0] : { kind: 'and', children, start: children[0].start };
  }
  function or() {
    const children = [and()];
    while (accept('or')) children.push(and());
    return children.length === 1 ? children[0] : { kind: 'or', children, start: children[0].start };
  }
  const ast = or();
  if (peek().value) error('Unexpected ' + JSON.stringify(peek().value), peek().start);
  function validate(node, bindings = new Map(), condition = true) {
    if (node.kind === 'path') {
      const [head, ...tail] = node.parts;
      const bound = bindings.get(head);
      const path = bound ? [bound.path, ...tail].join('.') : node.parts.join('.');
      const field = Object.hasOwn(fields, path) ? fields[path] : null;
      if (!field) error('Unknown field ' + path, node.start, node.end);
      const traversed = bound ? [...(bound.collections || []), bound.path] : [];
      if (field.collections.some((collection) => !traversed.includes(collection)))
        error('Bind ' + field.collections.at(-1) + ' with any()', node.start, node.end);
      node.field = field;
      if (condition && field.type !== 'boolean') error('Expected a boolean expression', node.start);
    } else if (node.kind === 'any') {
      if (bindings.size)
        error('Nested any() is unsupported; use a single collection or flat derived object set', node.start);
      validate(node.collection, bindings, false);
      const field = node.collection.field;
      if (field.type !== 'list' || field.item_type !== 'object')
        error('any() requires an object collection', node.collection.start);
      if (bindings.has(node.variable) || Object.hasOwn(fields, node.variable))
        error('Choose a distinct local variable', node.start);
      const local = new Map(bindings).set(node.variable, field);
      validate(node.condition, local, true);
    } else if (node.kind === 'compare') {
      validate(node.left, bindings, false);
      validate(node.right, bindings, false);
      if (!node.left.field && !node.right.field) error('Compare at least one field', node.start);
      const left = node.left.field,
        right = node.right.field;
      const type = (node) =>
        node.field?.type === 'integer'
          ? 'number'
          : node.field?.type ||
            (node.value === null ? 'null' : Array.isArray(node.value) ? 'list' : typeof node.value);
      const leftType = type(node.left),
        rightType = type(node.right);
      const compatible = (a, b) =>
        a === b ||
        a === 'null' ||
        b === 'null' ||
        (a === 'integer' && b === 'number') ||
        (a === 'number' && b === 'integer');
      const scalar = (value) => !['object', 'list'].includes(value);
      if (['in', 'not in'].includes(node.op)) {
        if (!scalar(leftType)) error('Membership requires a scalar on the left', node.left.start);
        if (['search_text', 'author_text'].includes(right?.path)) {
          if (leftType !== 'string') error('Text membership requires a string', node.left.start);
        } else if (right?.type === 'list' && right.item_type !== 'object') {
          if (!compatible(leftType, right.item_type))
            error('Membership value has the wrong type', node.left.start);
        } else if (node.right.kind === 'literal' && Array.isArray(node.right.value)) {
          if (node.right.value.some((value) => !compatible(leftType, value === null ? 'null' : typeof value)))
            error('List values must match the field type', node.right.start);
        } else error('Membership requires a list on the right', node.right.start);
      } else if (!scalar(leftType) || !scalar(rightType)) {
        error('Use membership or any() for a collection', node.start);
      } else if (!compatible(leftType, rightType)) {
        error('Comparison values must have compatible types', node.start);
      }
      if (
        ['<', '<=', '>', '>='].includes(node.op) &&
        [left, right].some(
          (field) =>
            field && (field.vocabulary || field.options || field.reference_name || field.type === 'boolean'),
        )
      )
        error('This field supports equality or membership, not ordering', node.start);
      const field = left || right,
        literal = left ? node.right : node.left;
      if (field && literal.kind === 'literal' && (field.vocabulary || field.options)) {
        const vocabulary = vocabularies[field.vocabulary] || {};
        const allowed = field.options || Object.keys(vocabulary.values || {});
        const canonical = (value) => {
          if (value === null) return value;
          const seen = new Set();
          while (Object.hasOwn(vocabulary.aliases || {}, value) && !seen.has(value)) {
            seen.add(value);
            value = vocabulary.aliases[value];
          }
          if (!allowed.includes(value))
            error('Unknown value ' + JSON.stringify(value) + ' for ' + field.path, literal.start);
          return value;
        };
        literal.value = Array.isArray(literal.value) ? literal.value.map(canonical) : canonical(literal.value);
        if (field.vocabulary) node.vocabulary = { parents: vocabulary.parents || {}, fieldOnLeft: Boolean(left) };
      }
    } else if (node.kind === 'presence') validate(node.path, bindings, false);
    else if (node.kind === 'not') validate(node.child, bindings);
    else if (node.children) node.children.forEach((child) => validate(child, bindings));
    else if (condition && typeof node.value !== 'boolean') error('Expected a boolean condition', node.start);
  }
  validate(ast);
  return ast;
}
// Full case folding for the NFKC-normalized characters where Unicode
// case folding differs from lowercase. Cherokee folds to uppercase.
const foldOverrides = {
  ß: 'ss',
  ǰ: 'ǰ',
  'ͅ': 'ι',
  ΐ: 'ΐ',
  ΰ: 'ΰ',
  ς: 'σ',
  ᲀ: 'в',
  ᲁ: 'д',
  ᲂ: 'о',
  ᲃ: 'с',
  ᲄ: 'т',
  ᲅ: 'т',
  ᲆ: 'ъ',
  ᲇ: 'ѣ',
  ᲈ: 'ꙋ',
  ẖ: 'ẖ',
  ẗ: 'ẗ',
  ẘ: 'ẘ',
  ẙ: 'ẙ',
  ẞ: 'ss',
  ὐ: 'ὐ',
  ὒ: 'ὒ',
  ὔ: 'ὔ',
  ὖ: 'ὖ',
  ᾀ: 'ἀι',
  ᾁ: 'ἁι',
  ᾂ: 'ἂι',
  ᾃ: 'ἃι',
  ᾄ: 'ἄι',
  ᾅ: 'ἅι',
  ᾆ: 'ἆι',
  ᾇ: 'ἇι',
  ᾈ: 'ἀι',
  ᾉ: 'ἁι',
  ᾊ: 'ἂι',
  ᾋ: 'ἃι',
  ᾌ: 'ἄι',
  ᾍ: 'ἅι',
  ᾎ: 'ἆι',
  ᾏ: 'ἇι',
  ᾐ: 'ἠι',
  ᾑ: 'ἡι',
  ᾒ: 'ἢι',
  ᾓ: 'ἣι',
  ᾔ: 'ἤι',
  ᾕ: 'ἥι',
  ᾖ: 'ἦι',
  ᾗ: 'ἧι',
  ᾘ: 'ἠι',
  ᾙ: 'ἡι',
  ᾚ: 'ἢι',
  ᾛ: 'ἣι',
  ᾜ: 'ἤι',
  ᾝ: 'ἥι',
  ᾞ: 'ἦι',
  ᾟ: 'ἧι',
  ᾠ: 'ὠι',
  ᾡ: 'ὡι',
  ᾢ: 'ὢι',
  ᾣ: 'ὣι',
  ᾤ: 'ὤι',
  ᾥ: 'ὥι',
  ᾦ: 'ὦι',
  ᾧ: 'ὧι',
  ᾨ: 'ὠι',
  ᾩ: 'ὡι',
  ᾪ: 'ὢι',
  ᾫ: 'ὣι',
  ᾬ: 'ὤι',
  ᾭ: 'ὥι',
  ᾮ: 'ὦι',
  ᾯ: 'ὧι',
  ᾲ: 'ὰι',
  ᾳ: 'αι',
  ᾴ: 'άι',
  ᾶ: 'ᾶ',
  ᾷ: 'ᾶι',
  ᾼ: 'αι',
  ῂ: 'ὴι',
  ῃ: 'ηι',
  ῄ: 'ήι',
  ῆ: 'ῆ',
  ῇ: 'ῆι',
  ῌ: 'ηι',
  ῒ: 'ῒ',
  ῖ: 'ῖ',
  ῗ: 'ῗ',
  ῢ: 'ῢ',
  ῤ: 'ῤ',
  ῦ: 'ῦ',
  ῧ: 'ῧ',
  ῲ: 'ὼι',
  ῳ: 'ωι',
  ῴ: 'ώι',
  ῶ: 'ῶ',
  ῷ: 'ῶι',
  ῼ: 'ωι',
};
function normalized(value) {
  return Array.from(String(value).normalize('NFKC'), (character) => {
    if (/[\u13a0-\u13ff\uab70-\uabbf]/u.test(character)) return character.toUpperCase();
    return foldOverrides[character] || character.toLowerCase();
  })
    .join('')
    .replace(/[\s_\p{Dash_Punctuation}]+/gu, '');
}
function name(value, version) {
  const raw = String(value).trim();
  const match = raw.match(/^(.*?)\s+v?(\d+(?:\.\d+)+)$/i);
  const base = match ? match[1] : raw;
  const release = version != null ? String(version) : match?.[2];
  return {
    reference: true,
    raw,
    base: normalized(base),
    version: release == null ? null : normalized(release),
    full: normalized(release == null ? raw : base + ' ' + release),
  };
}
function nameEqual(left, right, membership = false) {
  const a = left?.reference === true ? left : name(left),
    b = right?.reference === true ? right : name(right);
  return (
    a.full === b.full || (a.base === b.base && ((membership && a.version === null) || a.version === b.version))
  );
}
function nameLabel(value) {
  return value.raw + (value.version && !value.raw.endsWith(value.version) ? ' ' + value.version : '');
}
const own = (obj, key) =>
  obj != null && typeof obj === 'object' && Object.hasOwn(obj, key) && obj[key] !== undefined ? obj[key] : UNKNOWN;
function resolve(obj, parts) {
  let value = obj;
  for (const key of parts) {
    value = own(value, key);
    if (value === UNKNOWN) break;
  }
  return value;
}
function evaluate(ast, record, locals = new Map(), budget = { left: 20000 }) {
  if (--budget.left < 0) throw Error('Query computation limit exceeded. Narrow the expression.');
  const ev = (node) => evaluate(node, record, locals, budget);
  if (ast.kind === 'literal') return ast.value;
  if (ast.kind === 'path') {
    const local = locals.has(ast.parts[0]);
    const origin = local ? locals.get(ast.parts[0]) : record;
    const value = resolve(origin, local ? ast.parts.slice(1) : ast.parts);
    if (value === UNKNOWN || value === null || !ast.field?.reference_name) return value;
    const wrap = (v) => (v?.reference === true ? v : name(v));
    if (!Array.isArray(value)) return wrap(value);
    const wrapped = value.map(wrap);
    if (value[INCOMPLETE]) wrapped[INCOMPLETE] = value[INCOMPLETE];
    return wrapped;
  }
  if (ast.kind === 'presence') return (ev(ast.path) === UNKNOWN) === (ast.op === 'missing');
  const truth = (value) => (typeof value === 'boolean' ? value : UNKNOWN);
  if (ast.kind === 'not') {
    const value = truth(ev(ast.child));
    return value === UNKNOWN ? UNKNOWN : !value;
  }
  if (ast.kind === 'and' || ast.kind === 'or') {
    const decisive = ast.kind === 'and' ? false : true;
    let unknown = false;
    for (const child of ast.children) {
      const value = truth(ev(child));
      if (value === decisive) return decisive;
      if (value === UNKNOWN) unknown = true;
    }
    return unknown ? UNKNOWN : !decisive;
  }
  if (ast.kind === 'any') {
    const rows = ev(ast.collection);
    if (rows === UNKNOWN || !Array.isArray(rows)) return UNKNOWN;
    let unknown = false;
    for (const row of rows) {
      const value = truth(evaluate(ast.condition, record, new Map(locals).set(ast.variable, row), budget));
      if (value === true) return true;
      if (value === UNKNOWN) unknown = true;
    }
    for (const context of rows[INCOMPLETE] || []) {
      if (truth(evaluate(ast.condition, record, new Map(locals).set(ast.variable, context), budget)) !== false)
        unknown = true;
    }
    return unknown ? UNKNOWN : false;
  }
  const left = ev(ast.left),
    right = ev(ast.right);
  if (left === UNKNOWN || right === UNKNOWN) return UNKNOWN;
  const reference = ast.left.field?.reference_name || ast.right.field?.reference_name;
  const missingTerm = (value) => ['unknown', 'not_reported', 'not_applicable'].includes(value);
  const missingValue = (value) => value === null || (!Array.isArray(value) && missingTerm(value));
  const explicitMissing = (value) =>
    value === null ||
    (Array.isArray(value) ? value.some((v) => v === null || missingTerm(v)) : missingTerm(value));
  const fieldValue = ast.left.field ? left : right,
    requested = ast.left.field ? right : left;
  // Explicitly collected uncertainty is searchable, but cannot establish a negative fact.
  if ((fieldValue === null || (ast.vocabulary && missingValue(fieldValue))) && !explicitMissing(requested))
    return UNKNOWN;
  const eq = (a, b, membership = false) =>
    reference && a !== null && b !== null ? nameEqual(a, b, membership) : a === b;
  const member = (actual, requested) => {
    if (!ast.vocabulary) return eq(actual, requested, Boolean(ast.right.field));
    const parents = ast.vocabulary.parents,
      seen = new Set();
    while (actual !== requested && Object.hasOwn(parents, actual) && !seen.has(actual)) {
      seen.add(actual);
      actual = parents[actual];
    }
    return actual === requested;
  };
  if (ast.op === '==' || ast.op === '!=') return eq(left, right) === (ast.op === '==');
  if (['in', 'not in'].includes(ast.op)) {
    if (
      ['search_text', 'author_text'].includes(ast.right.field?.path) &&
      typeof left === 'string' &&
      typeof right === 'string'
    )
      return right.toLowerCase().includes(left.toLowerCase()) === (ast.op === 'in');
    if (!Array.isArray(right)) return UNKNOWN;
    const found = right.some((value) =>
      ast.vocabulary
        ? ast.vocabulary.fieldOnLeft
          ? member(left, value)
          : member(value, left)
        : eq(left, value, Boolean(ast.right.field)),
    );
    if (
      !found &&
      (right[INCOMPLETE]?.length || (ast.vocabulary && !explicitMissing(requested) && right.some(missingTerm)))
    )
      return UNKNOWN;
    return found === (ast.op === 'in');
  }
  if (
    left === null ||
    right === null ||
    typeof left !== typeof right ||
    !['string', 'number'].includes(typeof left)
  )
    return UNKNOWN;
  return {
    '<': () => left < right,
    '<=': () => left <= right,
    '>': () => left > right,
    '>=': () => left >= right,
  }[ast.op]();
}
function print(ast) {
  if (ast.kind === 'path') return ast.parts.join('.');
  if (ast.kind === 'literal') {
    if (Array.isArray(ast.value))
      return '[' + ast.value.map((value) => print({ kind: 'literal', value })).join(', ') + ']';
    return ast.value === null
      ? 'None'
      : ast.value === true
        ? 'True'
        : ast.value === false
          ? 'False'
          : JSON.stringify(ast.value);
  }
  if (ast.kind === 'compare') return print(ast.left) + ' ' + ast.op + ' ' + print(ast.right);
  if (ast.kind === 'presence') return ast.op + '(' + print(ast.path) + ')';
  if (ast.kind === 'any')
    return 'any(' + print(ast.condition) + ' for ' + ast.variable + ' in ' + print(ast.collection) + ')';
  if (ast.kind === 'not') return 'not (' + print(ast.child) + ')';
  return ast.children
    .map((child) => (child.kind === 'and' || child.kind === 'or' ? '(' + print(child) + ')' : print(child)))
    .join(' ' + ast.kind + ' ');
}
export { lex, parse, evaluate, print, name, nameLabel, normalized, INCOMPLETE };
