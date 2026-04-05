import {basicSetup, EditorView} from "../vendor/codemirror-bundle.js"
import {EditorState} from "../vendor/codemirror-bundle.js"
import {keymap, indentWithTab} from "../vendor/codemirror-bundle.js"
import {sql, MySQL} from "../vendor/codemirror-bundle.js"

let editorView = null;

export function initEditor(parentElement) {
    if (editorView) {
        editorView.destroy();
    }
    editorView = new EditorView({
        state: EditorState.create({
            doc: "",
            extensions: [
                basicSetup,
                keymap.of([indentWithTab]),
                sql({dialect: MySQL}),
                EditorView.lineWrapping,
                EditorView.theme({
                    "&": {minHeight: "200px", fontSize: "15px", border: "1px solid #ccc", borderRadius: "4px"},
                    ".cm-content": {fontFamily: "'Consolas', 'Monaco', monospace", padding: "8px"},
                }),
            ],
        }),
        parent: parentElement,
    });
    return editorView;
}

export function getSQL() {
    return editorView ? editorView.state.doc.toString() : "";
}

export function setSQL(text) {
    if (editorView) {
        editorView.dispatch({
            changes: {from: 0, to: editorView.state.doc.length, insert: text}
        });
    }
}

export function clearEditor() {
    setSQL("");
}
