// The field catalog and shared lexer's spans are the editor's language description.
const identifiers = /^[a-zA-Z_]\w*$/;
const comparisons = new Set(['==', '!=', '<', '<=', '>', '>=', 'in', 'not']);
const keywords = new Set(['and', 'or', 'not', 'exists', 'missing', 'any', 'for', 'in']);
const literal = (value) => JSON.stringify(value);
const isString = (token) => /^["']/.test(token?.value || '');
const scalar = (type) => ({ integer: 'int', number: 'float', string: 'str', boolean: 'bool' })[type] || type;

export function fieldType(field) {
  if (field.format === 'date') return 'date';
  if (field.type === 'list')
    return `list[${field.vocabulary || field.options ? 'enum' : field.item_type === 'object' ? field.item_model || 'object' : scalar(field.item_type)}]`;
  if (field.vocabulary || field.options) return 'enum';
  if (field.type === 'object')
    return field.path
      .split('.')
      .at(-1)
      .replace(/(^|_)(\w)/g, (_, p, c) => c.toUpperCase());
  return scalar(field.type);
}

export function createContext(expression, vocabularies, definitions, isStructured) {
  const fields = vocabularies.fields;
  const options = new Map(definitions.filter((field) => field.path).map((field) => [field.path, field]));
  const terms = (field) =>
    (options.get(field.path)?.options || (field.options || []).map((value) => ({ value, label: value }))).filter(
      (option) => option.value !== 'missing',
    );
  function tokens(text) {
    try {
      return expression.lex(text, { tolerant: true }).filter((token) => token.value);
    } catch {
      return [];
    }
  }

  function paths(list) {
    const result = [];
    for (let i = 0; i < list.length; i++) {
      const first = list[i];
      if (!identifiers.test(first.value)) continue;
      let path = first.value,
        end = first.end;
      while (list[i + 1]?.value === '.' && list[i + 2] && identifiers.test(list[i + 2].value)) {
        path += '.' + list[i + 2].value;
        end = list[i + 2].end;
        i += 2;
      }
      result.push({ path, start: first.start, end });
    }
    return result;
  }

  // The language supports a single comprehension layer. Its binding is explicit,
  // including when editing the condition before the collection declaration.
  function binding(list, pos) {
    let scope = null;
    for (let i = 0; i < list.length - 1; i++) {
      if (list[i].value !== 'any' || list[i + 1].value !== '(') continue;
      let depth = 1,
        bound = null,
        end = Infinity;
      for (let j = i + 2; j < list.length; j++) {
        const token = list[j];
        if (token.value === '(') depth++;
        if (token.value === ')' && --depth === 0) {
          end = token.end;
          break;
        }
        if (
          depth === 1 &&
          token.value === 'for' &&
          identifiers.test(list[j + 1]?.value || '') &&
          list[j + 2]?.value === 'in'
        ) {
          const collection = paths(list.slice(j + 3))[0];
          bound = { name: list[j + 1].value, forStart: token.start };
          if (
            collection &&
            fields[collection.path]?.item_type === 'object' &&
            !fields[collection.path].collections.length
          ) {
            bound.collection = collection.path;
          }
        }
      }
      if (pos >= list[i + 1].end && pos < end) scope = { ...bound, start: list[i].start };
    }
    return scope;
  }
  function resolved(path, local, pos) {
    if (local?.collection && pos < local.forStart && path.startsWith(local.name + '.')) {
      const name = local.collection + path.slice(local.name.length);
      const field = fields[name];
      return field?.collections.length === 1 ? field : null;
    }
    const field = fields[path];
    return field && !field.collections.length ? field : null;
  }
  function structured(text) {
    return (
      !/^text:/i.test(text.trim()) &&
      !/^https?:\/\//i.test(text.trim()) &&
      !/^10\.\d{4,9}\//.test(text.trim()) &&
      isStructured(text.trim(), fields)
    );
  }
  function describe(field) {
    const values = terms(field);
    const range = [
      field.minimum != null ? `≥ ${field.minimum}` : '',
      field.maximum != null ? `≤ ${field.maximum}` : '',
      field.exclusiveMinimum != null ? `> ${field.exclusiveMinimum}` : '',
      field.exclusiveMaximum != null ? `< ${field.exclusiveMaximum}` : '',
    ]
      .filter(Boolean)
      .join(', ');
    return [
      field.path,
      field.description,
      field.unit && `Unit: ${field.unit}`,
      range && `Range: ${range}`,
      values.length &&
        `Values: ${values
          .slice(0, 12)
          .map((option) => option.value)
          .join(', ')}${values.length > 12 ? '…' : ''}`,
      field.format === 'date' && 'Example: "2026-01-01"',
    ].filter(Boolean);
  }

  function fieldChoices(prefix, local, pos) {
    let scoped = prefix;
    if (local?.collection && pos < local.forStart && prefix === local.name) scoped = local.collection;
    else if (local?.collection && pos < local.forStart && prefix.startsWith(local.name + '.'))
      scoped = local.collection + prefix.slice(local.name.length);
    const bound = scoped !== prefix;
    const root = prefix ? scoped + '.' : '';
    const entries = Object.values(fields).filter(
      (field) =>
        field.queryable !== false &&
        field.path.startsWith(root) &&
        !field.path.slice(root.length).includes('.') &&
        (bound
          ? field.collections.length === 1 && field.collections[0] === local.collection
          : field.collections.length === 0),
    );
    const result = entries.map((field) => ({
      label: field.path.slice(root.length),
      detail: fieldType(field),
      type: field.type === 'object' || field.item_type === 'object' ? 'namespace' : 'property',
      field,
    }));
    if (!prefix && local?.collection && pos < local.forStart)
      result.unshift({
        label: local.name,
        detail: local.collection.split('.').at(-1),
        type: 'variable',
        append: '.',
      });
    return result;
  }
  function valueChoices(field) {
    if (field.type === 'boolean')
      return ['True', 'False', ...(field.nullable ? ['None'] : [])].map((label) => ({ label, type: 'constant' }));
    if (field.format === 'date') return [{ label: '"2026-01-01"', detail: 'YYYY-MM-DD', type: 'constant' }];
    return terms(field).map((option) => ({
      label: ['number', 'integer'].includes(field.type) ? String(option.value) : literal(option.value),
      detail: option.label !== option.value ? option.label : '',
      info: vocabularies.vocabularies?.[field.vocabulary]?.definitions?.[option.value],
      type: 'constant',
    }));
  }
  const keywordChoices = (names) => names.map((label) => ({ label, type: 'keyword' }));

  function complete(text, pos, explicit) {
    if (/^\s*(?:text:|https?:\/\/|10\.\d{4,9}\/)/i.test(text)) return null;
    const list = tokens(text);
    const local = binding(list, pos);
    const current =
      list.find(
        (token) =>
          token.start < pos &&
          token.end >= pos &&
          (identifiers.test(token.value) || isString(token) || /^[!<>=]+$/.test(token.value)),
      ) || list.find((token) => token.start === pos && (identifiers.test(token.value) || isString(token)));
    const from = current?.start ?? pos,
      to = current?.end ?? pos;
    const left = list.filter((token) => token.end <= from && token !== current);
    const preceding = left.at(-1);
    const lastPath = paths(left).at(-1);
    const leftField = lastPath && resolved(lastPath.path, local, lastPath.start);
    const fragment = text.slice(from, pos);
    const known = structured(text);

    if (
      isString(current) ||
      (preceding && comparisons.has(preceding.value)) ||
      preceding?.value === '[' ||
      preceding?.value === ','
    ) {
      // Look up the field involved in the comparison, irrespective of quote completion.
      if (leftField && left.some((token) => token.start >= lastPath.end && comparisons.has(token.value))) {
        const values = valueChoices(leftField).filter(
          (option) => explicit || option.label !== fragment || pos < to,
        );
        return values.length ? { from, to, options: values } : null;
      }
      if (isString(current)) return null;
    }
    const prefix = preceding?.value === '.' ? paths(left.slice(0, -1)).at(-1)?.path : '';
    const inCollection =
      local?.forStart != null && left.some((token) => token.value === 'in' && token.start > local.forStart);
    if (prefix) {
      let candidates = fieldChoices(prefix, local, pos);
      if (inCollection)
        candidates = candidates.filter(
          (option) => option.field.type === 'object' || option.field.item_type === 'object',
        );
      candidates = candidates.filter(
        (option) => explicit || option.label !== fragment || pos < to || option.field?.type === 'object',
      );
      return candidates.length ? { from, to, options: candidates } : null;
    }
    if (leftField && lastPath.end === preceding?.end && (!current || /^[!<>=]+$/.test(fragment))) {
      const operators = (leftField.operations || []).filter(
        (op) =>
          ((comparisons.has(op) && op !== 'not') || op === 'not in') &&
          !['list', 'object'].includes(leftField.type),
      );
      if (operators.length && (known || explicit || fragment))
        return { from, to, options: keywordChoices(operators).map((option) => ({ ...option, append: ' ' })) };
    }
    if (inCollection && preceding?.value === 'in') {
      const collections = Object.values(fields).filter((f) => f.item_type === 'object' && !f.collections.length);
      return {
        from,
        to,
        options: collections.map((field) => ({
          label: field.path,
          detail: fieldType(field),
          field,
          type: 'namespace',
        })),
      };
    }
    const atOperand = !preceding || ['(', 'and', 'or', 'not', 'in'].includes(preceding.value);
    if (
      !atOperand &&
      (known || explicit) &&
      (!fragment || ['and', 'or', 'for'].some((word) => word.startsWith(fragment)))
    ) {
      const names = ['and', 'or', ...(local && !local.collection ? ['for'] : [])];
      return { from, to, options: keywordChoices(names).map((option) => ({ ...option, append: ' ' })) };
    }
    if (!atOperand) return null;
    let candidates = fieldChoices('', local, pos);
    const member =
      preceding?.value === 'in' &&
      (isString(left.at(-2)) || (left.at(-2)?.value === 'not' && isString(left.at(-3))));
    if (member)
      candidates = candidates.filter(
        (option) =>
          option.field?.type === 'object' ||
          (option.field?.type === 'list' && option.field.item_type !== 'object') ||
          ['search_text', 'author_text'].includes(option.label),
      );
    const func = member ? [] : keywordChoices(['exists', 'missing', ...(!local ? ['any'] : []), 'not']);
    if (
      !known &&
      !explicit &&
      (!fragment ||
        ![...candidates, ...func].some((option) => option.label.startsWith(fragment)) ||
        /^\p{Lu}/u.test(fragment))
    )
      return null;
    if (preceding?.value === '(' && left.at(-2)?.value === 'any' && !local?.collection) {
      return {
        from,
        to,
        options: Object.values(fields)
          .filter((f) => f.item_type === 'object' && !f.collections.length)
          .map((field) => ({
            label: field.path,
            detail: fieldType(field),
            field,
            type: 'namespace',
            collectionSnippet: true,
          })),
      };
    }
    return { from, to, options: [...candidates, ...func] };
  }

  function hover(text, pos) {
    const list = tokens(text);
    if (!structured(text)) return null;
    const path = paths(list).find((item) => item.start <= pos && pos <= item.end);
    const field = path && resolved(path.path, binding(list, pos), pos);
    return field ? { ...path, field } : null;
  }
  function marks(text) {
    const list = tokens(text);
    if (!structured(text)) return [];
    const result = [];
    for (const token of list) {
      let kind = isString(token)
        ? 'literal'
        : keywords.has(token.value) || comparisons.has(token.value)
          ? 'keyword'
          : /^(True|False|None|-?\d)/.test(token.value)
            ? 'literal'
            : '';
      if (kind) result.push({ ...token, kind });
    }
    for (const path of paths(list)) {
      if (resolved(path.path, binding(list, path.start), path.start)) result.push({ ...path, kind: 'field' });
    }
    return result.sort((a, b) => a.start - b.start || a.end - b.end);
  }
  return { complete, hover, describe, marks };
}

export function normalizePaste(text, before = '') {
  if (!/[\r\n]/.test(text)) return text;
  let quote = '',
    escape = false,
    whitespace = false,
    result = '';
  function consume(ch) {
    if (quote) {
      if (escape) escape = false;
      else if (ch === '\\') escape = true;
      else if (ch === quote) quote = '';
    } else if (ch === '"' || ch === "'") quote = ch;
  }
  for (const ch of before) consume(ch);
  for (const ch of text) {
    if (quote) {
      result += ch;
      consume(ch);
    } else if (/\s/.test(ch)) {
      whitespace = true;
    } else {
      if (whitespace) result += ' ';
      whitespace = false;
      result += ch;
      consume(ch);
    }
  }
  return result + (whitespace ? ' ' : '');
}
