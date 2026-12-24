import { EditorState, Transaction } from '@codemirror/state';
import { EditorView, keymap, placeholder, Decoration, ViewPlugin, hoverTooltip, tooltips } from '@codemirror/view';
import { defaultKeymap, history, historyKeymap, isolateHistory, undo, redo } from '@codemirror/commands';
import { bracketMatching } from '@codemirror/language';
import {
  autocompletion,
  completionKeymap,
  closeCompletion,
  acceptCompletion,
  snippetCompletion,
  startCompletion,
  pickedCompletion,
  insertCompletionText,
} from '@codemirror/autocomplete';
import { setDiagnostics } from '@codemirror/lint';
import { createContext, fieldType, normalizePaste } from './query-context.js';

export function create(
  parent,
  { expression, vocabularies, definitions, isStructured, onChange, onCommit, onEscape, onComplete, onComposition },
) {
  const language = createContext(expression, vocabularies, definitions, isStructured);
  let writing = false,
    composing = false,
    hasDiagnostics = false;
  function fieldInfo(field) {
    const dom = document.createElement('div');
    dom.className = 'query-field-info';
    const header = document.createElement('div');
    header.className = 'query-field-head';
    const heading = document.createElement('strong');
    heading.textContent = field.label;
    const type = document.createElement('span');
    type.textContent = fieldType(field);
    header.append(heading, type);
    const path = document.createElement('code');
    path.textContent = field.path;
    dom.append(header, path);
    for (const line of language.describe(field).slice(1)) {
      const p = document.createElement('p');
      p.textContent = line;
      dom.append(p);
    }
    return dom;
  }
  const highlight = ViewPlugin.fromClass(
    class {
      constructor(view) {
        this.updateMarks(view);
      }
      update(update) {
        if (update.docChanged) this.updateMarks(update.view);
      }
      updateMarks(view) {
        this.decorations = Decoration.set(
          language
            .marks(view.state.doc.toString())
            .map((mark) => Decoration.mark({ class: 'query-' + mark.kind }).range(mark.start, mark.end)),
          true,
        );
      }
    },
    { decorations: (value) => value.decorations },
  );

  function source(context) {
    if (composing || context.view?.composing) return null;
    const text = context.state.doc.toString();
    const result = language.complete(text, context.pos, context.explicit);
    if (!result?.options.length) return null;
    if (context.explicit) onComplete();
    return {
      ...result,
      to: context.pos,
      options: result.options.map((option) => {
        const { field, append, collectionSnippet, ...completion } = option;
        if (field) completion.info = () => fieldInfo(field);
        const suffix = text.slice(result.to);
        if (collectionSnippet) {
          const closer = suffix.startsWith(')') ? '' : ')';
          Object.assign(
            completion,
            snippetCompletion(`x.\${condition} for x in ${field.path}${closer}`, completion),
          );
        } else if (['exists', 'missing', 'any'].includes(completion.label) && !suffix.startsWith('(')) {
          Object.assign(completion, snippetCompletion(completion.label + '(\${})', completion));
        } else {
          const extra =
            append ||
            (field?.type === 'object' && (!suffix || /^\s|\)/.test(suffix)) && !suffix.startsWith('.') ? '.' : '');
          completion.apply = completion.label + (extra && !suffix.startsWith(extra) ? extra : '');
        }
        const apply = completion.apply;
        const tail = result.to - context.pos;
        completion.apply = (view, picked, from, to) => {
          const end = to + tail;
          if (typeof apply === 'function') apply(view, picked, from, end);
          else
            view.dispatch({
              ...insertCompletionText(view.state, apply, from, end),
              annotations: pickedCompletion.of(picked),
            });
        };
        return completion;
      }),
    };
  }
  const hint = 'Search or filter · e.g. code.linked == True';
  const placeholderText = document.createElement('span');
  placeholderText.dataset.queryPlaceholder = hint;
  const view = new EditorView({
    parent,
    state: EditorState.create({
      extensions: [
        history(),
        EditorView.lineWrapping,
        bracketMatching(),
        tooltips({
          tooltipSpace: (view) => {
            const { clientWidth, clientHeight } = view.dom.ownerDocument.documentElement;
            return { left: 8, right: clientWidth - 8, top: 8, bottom: clientHeight - 8 };
          },
        }),
        EditorView.contentAttributes.of({
          id: 'search',
          role: 'searchbox',
          'aria-label': 'Search papers',
          'aria-describedby': 'command-help',
          'aria-keyshortcuts': '/ Control+k Meta+k Escape Control+Space',
          inputmode: 'search',
          autocorrect: 'off',
          autocapitalize: 'off',
          spellcheck: 'false',
          'aria-placeholder': hint,
        }),
        placeholder(placeholderText),
        EditorView.clipboardInputFilter.of((text, state) =>
          normalizePaste(text, state.sliceDoc(0, state.selection.main.from)),
        ),
        highlight,
        hoverTooltip((view, pos) => {
          if (composing || view.composing) return null;
          const item = language.hover(view.state.doc.toString(), pos);
          if (!item) return null;
          return { pos: item.start, end: item.end, above: true, create: () => ({ dom: fieldInfo(item.field) }) };
        }),
        autocompletion({
          override: [source],
          icons: false,
          defaultKeymap: false,
          maxRenderedOptions: 36,
          activateOnTypingDelay: 80,
        }),
        keymap.of([
          ...completionKeymap,
          { key: 'Tab', run: acceptCompletion },
          {
            key: 'Enter',
            run: () => {
              onCommit();
              return true;
            },
          },
          {
            key: 'Shift-Enter',
            run: () => {
              onCommit();
              return true;
            },
          },
          {
            key: 'Escape',
            run: () => {
              onEscape();
              return true;
            },
          },
          { key: 'Ctrl-z', run: undo },
          { key: 'Ctrl-Shift-z', run: redo },
          ...historyKeymap,
          ...defaultKeymap,
        ]),
        EditorView.updateListener.of((update) => {
          if (update.docChanged && !writing) {
            if (!composing && !view.composing) onChange();
          }
        }),
        EditorView.domEventHandlers({
          compositionstart: () => {
            composing = true;
            closeCompletion(view);
            onComposition(true);
          },
          compositionend: () => {
            composing = false;
            requestAnimationFrame(() => onComposition(false));
          },
          blur: () => {
            requestAnimationFrame(() => {
              if (!composing && !view.composing) onCommit();
            });
          },
        }),
      ],
    }),
  });
  view.contentDOM.setAttribute('aria-invalid', 'false');
  return {
    text: () => view.state.doc.toString(),
    setText(text, addToHistory = true) {
      if (view.state.doc.toString() === text) return;
      writing = true;
      view.dispatch({
        changes: { from: 0, to: view.state.doc.length, insert: text },
        selection: { anchor: text.length },
        annotations: [Transaction.addToHistory.of(addToHistory), isolateHistory.of('full')],
      });
      writing = false;
    },
    focus: () => view.focus(),
    composing: () => composing || view.composing,
    hideSuggestions: () => closeCompletion(view),
    complete: () => startCompletion(view),
    diagnostics(items) {
      if (!items.length && !hasDiagnostics) return;
      const length = view.state.doc.length;
      const clipped = (value) => Math.max(0, Math.min(length, value));
      const diagnostics = items.map((item) => ({
        from: clipped(item.start),
        to: clipped(Math.max(item.start, item.end)),
        severity: 'error',
        message: item.message,
      }));
      view.dispatch(setDiagnostics(view.state, diagnostics));
      hasDiagnostics = Boolean(diagnostics.length);
      view.contentDOM.setAttribute('aria-invalid', String(hasDiagnostics));
    },
  };
}
