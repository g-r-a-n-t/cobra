import { EditorState, StateEffect, StateField } from '@codemirror/state'
import { EditorView, Decoration, keymap, lineNumbers, highlightActiveLine, highlightActiveLineGutter } from '@codemirror/view'
import { defaultKeymap, history, historyKeymap, indentWithTab } from '@codemirror/commands'
import { indentUnit, bracketMatching, HighlightStyle, StreamLanguage, syntaxHighlighting } from '@codemirror/language'
import { tags } from '@lezer/highlight'

const cobra = StreamLanguage.define({
  name: 'cobra',
  startState: () => ({ indent: 0 }),
  token(stream, state) {
    if (stream.sol()) state.indent = stream.indentation()
    if (stream.eatSpace()) return null
    if (stream.match(/#.*/)) return 'comment'
    if (stream.match(/'(?:[^'\\]|\\.)*'?|"(?:[^"\\]|\\.)*"?/)) return 'string'
    if (stream.match(/0x[0-9a-f_]+|0b[01_]+|0o[0-7_]+|\d[\d_]*(?:\.\d+)?/i)) return 'number'
    if (stream.match(/\b(?:def|return|if|elif|else|for|while|in|and|or|not|assert|break|continue)\b/)) return 'keyword'
    if (stream.match(/\b(?:ether|gwei|wei|seconds?|minutes?|hours?|days?|weeks?|True|False)\b/)) return 'atom'
    if (stream.match(/[A-Za-z_]\w*/)) {
      if (stream.peek() === '(') return 'function'
      return stream.peek() === '.' ? 'namespace' : 'variableName'
    }
    if (stream.match(/[:([{]\s*(?=#|$)/)) state.indent += 4
    else stream.next()
    return null
  },
  indent(state, text) {
    return Math.max(0, state.indent - (/^[)\]}]/.test(text) ? 4 : 0))
  },
  languageData: { commentTokens: { line: '#' } },
  tokenTable: { function: tags.function(tags.variableName) },
})

const colors = HighlightStyle.define([
  { tag: tags.comment, color: '#8893a5', fontStyle: 'italic' },
  { tag: tags.string, color: '#a3daab' },
  { tag: tags.number, color: '#ffab7c' },
  { tag: tags.keyword, color: '#ce9ef8' },
  { tag: tags.atom, color: '#f19bba' },
  { tag: tags.function(tags.variableName), color: '#94bcff' },
  { tag: tags.namespace, color: '#74dace' },
  { tag: tags.variableName, color: '#e3e6ee' },
])

const mark = StateEffect.define()
const markers = StateField.define({
  create: () => Decoration.none,
  update(value, change) {
    if (change.docChanged) return Decoration.none
    for (const effect of change.effects) {
      if (!effect.is(mark)) continue
      const line = effect.value
      if (!line) return Decoration.none
      const from = change.state.doc.line(line).from
      return Decoration.set([Decoration.line({ class: 'problem' }).range(from)])
    }
    return value
  },
  provide: field => EditorView.decorations.from(field),
})

export function editor(parent, onEdit, onCursor) {
  const state = doc => EditorState.create({
    doc,
    extensions: [
      lineNumbers(), history(), highlightActiveLineGutter(), highlightActiveLine(),
      bracketMatching(), indentUnit.of('    '), EditorState.tabSize.of(4),
      cobra, syntaxHighlighting(colors), markers, EditorView.lineWrapping,
      EditorView.contentAttributes.of({ 'aria-label': 'Cobra source', autocapitalize: 'off' }),
      keymap.of([indentWithTab, ...defaultKeymap, ...historyKeymap]),
      EditorView.updateListener.of(update => {
        if (update.docChanged) onEdit(update.state.doc.toString())
        if (update.docChanged || update.selectionSet) {
          const pos = update.state.selection.main.head
          const line = update.state.doc.lineAt(pos)
          onCursor(line.number, pos - line.from + 1)
        }
      }),
    ],
  })
  const view = new EditorView({ parent, state: state('') })
  return {
    load(source) {
      view.setState(state(source))
      view.scrollDOM.scrollTop = 0
      onCursor(1, 1)
    },
    mark(line = 0) {
      view.dispatch({ effects: mark.of(line) })
    },
    jump({ line, column }) {
      const row = view.state.doc.line(line)
      const anchor = Math.min(row.to, row.from + column - 1)
      view.dispatch({ selection: { anchor }, scrollIntoView: true })
      view.focus()
    },
  }
}
