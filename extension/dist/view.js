"use strict";
var __createBinding = (this && this.__createBinding) || (Object.create ? (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    var desc = Object.getOwnPropertyDescriptor(m, k);
    if (!desc || ("get" in desc ? !m.__esModule : desc.writable || desc.configurable)) {
      desc = { enumerable: true, get: function() { return m[k]; } };
    }
    Object.defineProperty(o, k2, desc);
}) : (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    o[k2] = m[k];
}));
var __setModuleDefault = (this && this.__setModuleDefault) || (Object.create ? (function(o, v) {
    Object.defineProperty(o, "default", { enumerable: true, value: v });
}) : function(o, v) {
    o["default"] = v;
});
var __importStar = (this && this.__importStar) || (function () {
    var ownKeys = function(o) {
        ownKeys = Object.getOwnPropertyNames || function (o) {
            var ar = [];
            for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) ar[ar.length] = k;
            return ar;
        };
        return ownKeys(o);
    };
    return function (mod) {
        if (mod && mod.__esModule) return mod;
        var result = {};
        if (mod != null) for (var k = ownKeys(mod), i = 0; i < k.length; i++) if (k[i] !== "default") __createBinding(result, mod, k[i]);
        __setModuleDefault(result, mod);
        return result;
    };
})();
Object.defineProperty(exports, "__esModule", { value: true });
exports.AssistantViewProvider = void 0;
exports.setAssistantWebview = setAssistantWebview;
const vscode = __importStar(require("vscode"));
const extension_1 = require("./extension");
const bus_1 = require("./bus");
class AssistantViewProvider {
    constructor(ctx) {
        this.ctx = ctx;
    }
    resolveWebviewView(view) {
        const { webview } = view;
        webview.options = {
            enableScripts: true,
            localResourceRoots: [vscode.Uri.joinPath(this.ctx.extensionUri, 'media')]
        };
        const script = webview.asWebviewUri(vscode.Uri.joinPath(this.ctx.extensionUri, 'media', 'assets', 'rightview.js'));
        const style = webview.asWebviewUri(vscode.Uri.joinPath(this.ctx.extensionUri, 'media', 'assets', 'styles.css'));
        const csp = [
            `default-src 'none'`,
            `img-src ${webview.cspSource} https: data:`,
            `style-src ${webview.cspSource}`,
            `script-src 'nonce-xyz'`,
            `font-src ${webview.cspSource}`
        ].join('; ');
        webview.html = `
      <!DOCTYPE html>
      <html>
      <head>
        <meta charset="utf-8" />
        <meta http-equiv="Content-Security-Policy" content="${csp}" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <link rel="stylesheet" href="${style}">
      </head>
      <body>
        <div id="app"></div>
        <script nonce="xyz">window.__vscode__ = acquireVsCodeApi();</script>
        <script nonce="xyz" type="module" src="${script}"></script>
      </body>
      </html>
    `;
        // Expose this webview so commands can post messages to it
        (0, extension_1.setAssistantWebviewRef)(webview);
        const suggestionStore = new Map();
        // Wire centralized messaging (handles pre-commit toggle, etc.)
        (0, bus_1.wireWebviewMessaging)(webview, this.ctx);
        webview.onDidReceiveMessage(async (msg) => {
            if (!msg || !msg.type)
                return;
            // 0) Load chat history from backend
            if (msg.type === 'load-history-request') {
                try {
                    const cfg = vscode.workspace.getConfiguration();
                    const backendUrl = cfg.get('thiCodingAssistant.backendUrl', 'http://10.10.240.8:30014');
                    const url = `${backendUrl}/history?limit=50`;
                    const res = await fetch(url);
                    const data = await res.json().catch(() => ({}));
                    const history = (data?.history || []);
                    webview.postMessage({
                        type: 'load-history-response',
                        history: history,
                    });
                }
                catch (e) {
                    console.error('Failed to load history:', e);
                    webview.postMessage({
                        type: 'load-history-response',
                        history: [],
                    });
                }
                return;
            }
            // 0.5) Clear chat history
            if (msg.type === 'clear-history-request') {
                try {
                    const cfg = vscode.workspace.getConfiguration();
                    const backendUrl = cfg.get('thiCodingAssistant.backendUrl', 'http://10.10.240.8:30014');
                    const url = `${backendUrl}/history`;
                    await fetch(url, { method: 'DELETE' });
                    vscode.window.showInformationMessage('Chat history cleared.');
                }
                catch (e) {
                    console.error('Failed to clear history:', e);
                    vscode.window.showErrorMessage('Failed to clear chat history.');
                }
                return;
            }
            // 1) Mode changes from UI
            if (msg.type === 'mode-action') {
                const newMode = msg.mode;
                const action = msg.action;
                // Mode handled inline; no external handler needed
                console.log(`[Mode Action] action=${action}, mode=${newMode}`);
                vscode.window.showInformationMessage(`Switched to ${newMode} mode`);
                webview.postMessage({
                    type: 'mode-result',
                    ok: true,
                    action,
                    mode: newMode,
                    result: { message: `Mode switched to ${newMode}` },
                });
                return;
            }
            // 2) Apply suggestion: patch current file
            if (msg.type === 'suggestion-apply') {
                const suggestionId = msg.suggestionId;
                if (!suggestionId)
                    return;
                const record = suggestionStore.get(suggestionId);
                if (!record) {
                    vscode.window.showErrorMessage('Suggestion not found (maybe view was reloaded).');
                    return;
                }
                const editor = vscode.window.visibleTextEditors.find((ed) => ed.document.uri.toString() === record.documentUri) ?? vscode.window.activeTextEditor;
                if (!editor || editor.document.uri.toString() !== record.documentUri) {
                    vscode.window.showErrorMessage('Cannot apply suggestion: original file is not open.');
                    return;
                }
                await editor.edit((editBuilder) => {
                    editBuilder.replace(record.range, record.replacementCode);
                });
                suggestionStore.delete(suggestionId);
                vscode.window.showInformationMessage('Suggestion applied.');
                return;
            }
            // 3) Chat / suggestion / summary
            if (msg.type !== 'chat-send')
                return;
            const userText = msg.message?.text ?? '';
            const selectedModel = msg.model ?? '';
            const mode = msg.message?.mode ?? 'chat';
            const isSuggestionMode = mode === 'get-suggestions';
            const isSummaryMode = mode === 'code-summary';
            // For suggestion/summary modes: capture selection from active editor
            let selectionRange;
            let selectionCode = '';
            let documentUri = '';
            if (isSuggestionMode || isSummaryMode) {
                const editor = vscode.window.activeTextEditor;
                if (!editor) {
                    vscode.window.showErrorMessage(isSuggestionMode
                        ? 'No active editor for Get Suggestion.'
                        : 'No active editor for Code Summary.');
                    return;
                }
                const document = editor.document;
                const sel = editor.selection;
                selectionRange = sel;
                selectionCode = document.getText(sel);
                documentUri = document.uri.toString();
                if (!selectionCode.trim()) {
                    vscode.window.showErrorMessage(isSuggestionMode
                        ? 'Please select the code to get a suggestion for.'
                        : 'Please select the code to summarize.');
                    return;
                }
            }
            // Don't proceed if it's just showing selection without user text
            // (We allow empty message for suggestion or summary, but not for normal chat)
            if (!userText.trim() && !isSuggestionMode && !isSummaryMode) {
                return;
            }
            // Backend URL
            const cfg = vscode.workspace.getConfiguration();
            const baseUrl = cfg.get('thiCodingAssistant.backendUrl', 'http://10.10.240.8:30014');
            const url = `${baseUrl}/chat`;
            try {
                // Build prompt for LLM
                let promptForLLM = userText;
                if ((isSuggestionMode || isSummaryMode) && selectionRange) {
                    if (isSuggestionMode) {
                        // If user provided a custom message, use it, otherwise use default
                        if (userText.trim()) {
                            promptForLLM = userText.trim();
                        }
                        else {
                            promptForLLM =
                                'You are a coding assistant. The user has selected a fragment of code. ' +
                                    'Improve this code while keeping the behavior the same. ' +
                                    'Make it more readable, idiomatic, and robust. ' +
                                    'Return ONLY the improved code, no explanations, no markdown.\n\n' +
                                    'Selected code:\n' + selectionCode;
                        }
                    }
                    else if (isSummaryMode) {
                        // Code summary mode
                        if (userText.trim()) {
                            promptForLLM = userText.trim();
                        }
                        else {
                            promptForLLM =
                                'You are a coding assistant. The user has selected a fragment of code. ' +
                                    'Provide a clear and concise summary of what this code does. ' +
                                    'Explain the purpose, key logic, and any important details.\n\n' +
                                    'Selected code:\n' + selectionCode;
                        }
                    }
                }
                const payload = {
                    message: promptForLLM,
                    model: selectedModel,
                    mode,
                };
                if ((isSuggestionMode || isSummaryMode) && selectionRange) {
                    payload.context = {
                        kind: isSuggestionMode ? 'suggestion' : 'summary',
                        code: selectionCode,
                        documentUri,
                        selection: {
                            start: { line: selectionRange.start.line, character: selectionRange.start.character },
                            end: { line: selectionRange.end.line, character: selectionRange.end.character },
                        },
                    };
                }
                const res = await fetch(url, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload),
                });
                const data = await res.json().catch(() => ({}));
                const replyText = (typeof data?.response === 'string' && data.response) ||
                    (typeof data?.reply === 'string' && data.reply) ||
                    (typeof data?.text === 'string' && data.text) ||
                    (typeof data?.error === 'string' && data.error) ||
                    (await res.text().catch(() => '')) ||
                    `(No response from ${url})`;
                let suggestionId;
                if (isSuggestionMode && selectionRange && documentUri && res.ok) {
                    suggestionId = `sg-${Date.now()}`;
                    const suggestedCode = (typeof data?.suggestedCode === 'string' && data.suggestedCode) ||
                        replyText; // fallback: treat reply as code
                    suggestionStore.set(suggestionId, {
                        documentUri,
                        range: selectionRange,
                        replacementCode: suggestedCode,
                    });
                }
                webview.postMessage({
                    type: isSuggestionMode ? 'suggestion-receive' : 'chat-receive',
                    message: {
                        id: `a-${Date.now()}`,
                        role: res.ok ? 'assistant' : 'system',
                        text: replyText,
                        ts: Date.now(),
                        mode,
                        suggestionId,
                    },
                });
            }
            catch (e) {
                webview.postMessage({
                    type: 'chat-receive',
                    message: {
                        id: `s-${Date.now()}`,
                        role: 'system',
                        text: `Request failed: ${e?.message || String(e)}`,
                        ts: Date.now(),
                    },
                });
            }
        });
        view.onDidDispose(() => (0, extension_1.setAssistantWebviewRef)(undefined));
    }
}
exports.AssistantViewProvider = AssistantViewProvider;
// Re-export used in extension.ts import (avoid circular import pitfalls)
function setAssistantWebview(wv) {
    (0, extension_1.setAssistantWebviewRef)(wv);
}
//# sourceMappingURL=view.js.map