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
exports.resetSessionHistory = resetSessionHistory;
const vscode = __importStar(require("vscode"));
const extension_1 = require("./extension");
const bus_1 = require("./bus");
const cp = __importStar(require("child_process"));
const fs = __importStar(require("fs"));
const path = __importStar(require("path"));
const config_1 = require("./config");
// Session-scoped history: kept in-memory per VS Code session.
// visibleHistory drives what the webview shows when it reloads.
// contextHistory is what we send to the backend for conversation continuity.
const visibleHistory = [];
const contextHistory = [];
// Deduplicate pre-commit status forwards when fs.watch fires multiple events
let lastPrecommitStatusRaw = '';
const HISTORY_LIMIT = 50;
const CONTEXT_LIMIT = 100;
const recordVisible = (msg) => {
    visibleHistory.push(msg);
    if (visibleHistory.length > HISTORY_LIMIT) {
        visibleHistory.splice(0, visibleHistory.length - HISTORY_LIMIT);
    }
};
const recordContext = (msg) => {
    contextHistory.push(msg);
    if (contextHistory.length > CONTEXT_LIMIT) {
        contextHistory.splice(0, contextHistory.length - CONTEXT_LIMIT);
    }
};
// (Removed old pre-commit result file watcher artifacts)
class AssistantViewProvider {
    constructor(ctx) {
        this.ctx = ctx;
    }
    async resolveWebviewView(view) {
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
        // Try server backend first, then fall back to local
        let resolvedBackendUrl = null;
        let backendStatus = 'offline';
        const getBackendBaseUrl = async () => {
            // If already resolved, return cached value
            if (resolvedBackendUrl)
                return resolvedBackendUrl;
            // Try server backend first with a short timeout
            try {
                const serverTimeoutPromise = new Promise((_, reject) => setTimeout(() => reject(new Error('Timeout')), 1500));
                await Promise.race([
                    fetch(`${config_1.SERVER_BACKEND}/health`, { method: 'GET' }),
                    serverTimeoutPromise
                ]);
                resolvedBackendUrl = config_1.SERVER_BACKEND;
                backendStatus = 'server';
                return config_1.SERVER_BACKEND;
            }
            catch (e) {
                // Server unavailable or timed out, try local
                try {
                    const localTimeoutPromise = new Promise((_, reject) => setTimeout(() => reject(new Error('Timeout')), 1500));
                    await Promise.race([
                        fetch(`${config_1.LOCAL_BACKEND}/health`, { method: 'GET' }),
                        localTimeoutPromise
                    ]);
                    resolvedBackendUrl = config_1.LOCAL_BACKEND;
                    backendStatus = 'local';
                    return config_1.LOCAL_BACKEND;
                }
                catch (e2) {
                    // Both failed, use local as default but mark as offline
                    resolvedBackendUrl = config_1.LOCAL_BACKEND;
                    backendStatus = 'offline';
                    return config_1.LOCAL_BACKEND;
                }
            }
        };
        const suggestionStore = new Map();
        // Helper function to strip markdown code blocks
        const stripMarkdownCodeBlocks = (text) => {
            // Remove markdown code blocks (```language ... ```)
            return text
                .replace(/^```[\s\S]*?\n/m, '') // Remove opening fence with optional language
                .replace(/\n```$/m, '') // Remove closing fence
                .trim();
        };
        // Wire centralized messaging (handles pre-commit toggle, etc.)
        (0, bus_1.wireWebviewMessaging)(webview, this.ctx);
        // Inform webview of current pre-commit toggle state (default true)
        const savedPrecommit = this.ctx.workspaceState.get('precommit.enabled');
        const precommitEnabled = savedPrecommit === undefined ? true : savedPrecommit;
        webview.postMessage({ type: 'precommit-status', enabled: precommitEnabled });
        // Watch .git/thi-cat/precommit.json to forward simple system messages
        try {
            const baseFolder = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath || '';
            const gitRoot = await findGitRoot(baseFolder);
            if (gitRoot) {
                const statusDir = path.join(gitRoot, '.git', 'thi-cat');
                const statusFile = path.join(statusDir, 'precommit.json');
                // Initial forward if exists
                forwardPrecommitStatusIfExists(statusFile, webview);
                if (fs.existsSync(statusDir)) {
                    const watcher = fs.watch(statusDir, { persistent: false }, (event, filename) => {
                        if (!filename)
                            return;
                        if (filename.toString().toLowerCase() !== 'precommit.json')
                            return;
                        setTimeout(() => forwardPrecommitStatusIfExists(statusFile, webview), 50);
                    });
                    this.ctx.subscriptions.push({ dispose: () => watcher.close() });
                }
            }
        }
        catch { }
        webview.onDidReceiveMessage(async (msg) => {
            if (!msg || !msg.type)
                return;
            // 0) Load chat history from backend
            if (msg.type === 'load-history-request') {
                const history = visibleHistory.slice(-HISTORY_LIMIT);
                webview.postMessage({
                    type: 'load-history-response',
                    history,
                });
                return;
            }
            // 0.4) Manual code review of entire current file
            if (msg.type === 'manual-review-request') {
                const editor = vscode.window.activeTextEditor;
                if (!editor) {
                    webview.postMessage({
                        type: 'manual-review-response',
                        message: {
                            id: `s-${Date.now()}`,
                            role: 'system',
                            text: '⚠️ No active editor. Please open a file to review.',
                            ts: Date.now()
                        }
                    });
                    return;
                }
                const code = editor.document.getText();
                const fileName = editor.document.fileName;
                const documentUri = editor.document.uri.toString();
                if (!code.trim()) {
                    webview.postMessage({
                        type: 'manual-review-response',
                        message: {
                            id: `s-${Date.now()}`,
                            role: 'system',
                            text: '⚠️ File is empty.',
                            ts: Date.now()
                        }
                    });
                    return;
                }
                const baseUrl = await getBackendBaseUrl();
                const url = `${baseUrl}/review-selection`;
                try {
                    const res = await fetch(url, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            code: code,
                            path: fileName
                        })
                    });
                    const data = await res.json().catch(() => ({}));
                    if (data.status === 'OK') {
                        webview.postMessage({
                            type: 'manual-review-response',
                            message: {
                                id: `a-${Date.now()}`,
                                role: 'assistant',
                                text: '✅ **Perfect!** No critical issues found. Your code looks great!',
                                ts: Date.now()
                            }
                        });
                    }
                    else if (data.status === 'NEEDS_FIXES' && data.fixes) {
                        // Store fixes for apply/deny actions
                        for (const fix of data.fixes) {
                            const fixId = `fix-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
                            suggestionStore.set(fixId, {
                                documentUri,
                                lineNumber: fix.line - 1, // Convert to 0-indexed
                                replacement: fix.fix,
                                originalCode: undefined // Will be set by the UI if needed
                            });
                        }
                        // Send fixes to UI with proper formatting
                        const source = data.source || 'unknown';
                        const model = data.model || '';
                        const sourceInfo = source !== 'unknown' ? `_Reviewed by ${model} (${source})_` : '';
                        webview.postMessage({
                            type: 'manual-review-response',
                            fixes: data.fixes.map((fix, idx) => ({
                                id: Array.from(suggestionStore.keys())[idx],
                                line: fix.line,
                                type: fix.type,
                                why: fix.why,
                                fix: fix.fix
                            })),
                            sourceInfo: sourceInfo,
                            fixCount: data.fixes.length
                        });
                    }
                    else if (data.error) {
                        webview.postMessage({
                            type: 'manual-review-response',
                            message: {
                                id: `s-${Date.now()}`,
                                role: 'system',
                                text: `❌ Review failed: ${data.error}`,
                                ts: Date.now()
                            }
                        });
                    }
                    else {
                        webview.postMessage({
                            type: 'manual-review-response',
                            message: {
                                id: `s-${Date.now()}`,
                                role: 'system',
                                text: '❓ Unexpected response from backend',
                                ts: Date.now()
                            }
                        });
                    }
                }
                catch (e) {
                    webview.postMessage({
                        type: 'manual-review-response',
                        message: {
                            id: `s-${Date.now()}`,
                            role: 'system',
                            text: `❌ Review request failed: ${e?.message || String(e)}`,
                            ts: Date.now()
                        }
                    });
                }
                return;
            }
            // 0.5) Clear chat history
            if (msg.type === 'clear-history-request') {
                const choice = await vscode.window.showInformationMessage('Clear chat history?', { modal: true }, 'Clear view only', 'Clear view and context');
                if (!choice) {
                    webview.postMessage({ type: 'clear-history-response', ok: false, clearedContext: false });
                    return;
                }
                const clearContext = choice === 'Clear view and context';
                visibleHistory.length = 0;
                if (clearContext) {
                    contextHistory.length = 0;
                }
                webview.postMessage({ type: 'clear-history-response', ok: true, clearedContext: clearContext });
                return;
            }
            // 0.75) Fetch available models (with timeout fallback)
            if (msg.type === 'fetch-models') {
                const timeoutPromise = new Promise((_, reject) => setTimeout(() => reject(new Error('Timeout')), 2000));
                try {
                    const baseUrl = await getBackendBaseUrl();
                    const url = `${baseUrl}/models`;
                    const fetchPromise = fetch(url, { method: 'GET' });
                    const res = await Promise.race([fetchPromise, timeoutPromise]);
                    const data = await res.json().catch(() => ({}));
                    webview.postMessage({
                        type: 'models-loaded',
                        models: data.models || [],
                        source: data.source || 'unknown',
                        default: data.default || '',
                        warning: data.warning || (backendStatus === 'local' ? '(Using local backend - developer mode)' : '')
                    });
                }
                catch (e) {
                    // Re-check current backend status to provide accurate error message
                    // (status may have changed since initial resolution)
                    let currentStatus = backendStatus;
                    try {
                        const serverTimeoutPromise = new Promise((_, reject) => setTimeout(() => reject(new Error('Timeout')), 800));
                        await Promise.race([
                            fetch(`${config_1.SERVER_BACKEND}/health`, { method: 'GET' }),
                            serverTimeoutPromise
                        ]);
                        currentStatus = 'server';
                    }
                    catch {
                        try {
                            const localTimeoutPromise = new Promise((_, reject) => setTimeout(() => reject(new Error('Timeout')), 800));
                            await Promise.race([
                                fetch(`${config_1.LOCAL_BACKEND}/health`, { method: 'GET' }),
                                localTimeoutPromise
                            ]);
                            currentStatus = 'local';
                        }
                        catch {
                            currentStatus = 'offline';
                        }
                    }
                    if (currentStatus === 'offline') {
                        // Both backends failed - show user-friendly error
                        const errorRaw = e?.message || 'Connection failed';
                        const timestamp = new Date().toISOString();
                        // Explain error type more clearly
                        let errorExplanation;
                        if (errorRaw === 'Timeout') {
                            errorExplanation = 'Request timed out - backend did not respond within 3 seconds';
                        }
                        else if (errorRaw.includes('fetch') || errorRaw.includes('Failed')) {
                            errorExplanation = 'Network connection failed - unable to reach backend server';
                        }
                        else {
                            errorExplanation = errorRaw;
                        }
                        const warningMessage = `❌ CAT Backend Unavailable\n\n` +
                            `Connection Error: ${errorExplanation}\n` +
                            `Timestamp: ${timestamp}\n\n` +
                            `Please try:\n` +
                            `  1. Connect to THI VPN if not already connected\n` +
                            `  2. Click the refresh button to retry\n` +
                            `  3. Check your internet connection\n\n` +
                            `Developers: Run 'py app.py' in backend/ directory\n\n` +
                            `If the problem persists, contact:\n` +
                            `Raviteja.Boddu@thi.de with this error message.`;
                        webview.postMessage({
                            type: 'models-loaded',
                            models: [],
                            source: 'error',
                            default: '',
                            warning: warningMessage
                        });
                    }
                    else {
                        // Only server failed, local is working - fallback to Qwen via Groq
                        webview.postMessage({
                            type: 'models-loaded',
                            models: [{ name: 'qwen/qwen3-32b', parameter_size: 'via Groq' }],
                            source: 'groq',
                            default: 'qwen/qwen3-32b',
                            warning: 'Server backend unavailable. Using Qwen via Groq API (Ollama only available on Kubernetes cluster). Click refresh to retry.'
                        });
                    }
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
                // Use full selection range if available, otherwise fall back to single line
                const replaceRange = record.selectionRange
                    ? new vscode.Range(new vscode.Position(record.selectionRange.start.line, record.selectionRange.start.character), new vscode.Position(record.selectionRange.end.line, record.selectionRange.end.character))
                    : editor.document.lineAt(record.lineNumber).range;
                await editor.edit((editBuilder) => {
                    editBuilder.replace(replaceRange, record.replacement);
                });
                vscode.window.showInformationMessage('Fix applied successfully.');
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
            let fullFileContent = '';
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
                fullFileContent = document.getText();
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
            // Backend URL (resolve async)
            const baseUrl = await getBackendBaseUrl();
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
                                'You are a coding assistant. The user has selected a fragment of code from their file. ' +
                                    'Improve this code while keeping the behavior the same. ' +
                                    'Make it more readable, idiomatic, and robust. ' +
                                    '\n\nIMPORTANT: Return ONLY the exact code replacement for the selected section. ' +
                                    'Do NOT include function signatures, decorators, or any wrapper code. ' +
                                    'Do NOT include any explanations, markdown, code blocks, or comments.\n\n' +
                                    'Consider the context of the entire file.\n\n' +
                                    'Full file content:\n' + fullFileContent + '\n\n' +
                                    'Selected code to improve:\n' + selectionCode;
                        }
                    }
                    else if (isSummaryMode) {
                        // Code summary mode
                        if (userText.trim()) {
                            promptForLLM = userText.trim();
                        }
                        else {
                            promptForLLM =
                                'You are a coding assistant. The user has selected a fragment of code from their file. ' +
                                    'Consider the context of the entire file.\n\n' +
                                    'Task: Explain the selected code fragment in 1 - 2 sentences and what the input/output is..\n\n' +
                                    'Rules:\n' +
                                    '- Do not speculate beyond what can be inferred from the code and file context.\n' +
                                    '- Be concise and technically precise.\n' +
                                    '- Use the structure exactly as specified.\n\n' +
                                    'Response Structure:\n' +
                                    '1. Summary: <your summary here>\n' +
                                    '2. Input: <describe inputs>\n' +
                                    '3. Output: <describe outputs>\n\n' +
                                    'Full file content:\n' + fullFileContent + '\n' +
                                    'Selected code:\n' + selectionCode;
                        }
                    }
                }
                const userMsg = {
                    id: msg.message?.id || `u-${Date.now()}`,
                    role: 'user',
                    text: promptForLLM,
                    ts: Date.now(),
                    mode,
                };
                recordVisible(userMsg);
                recordContext(userMsg);
                const payload = {
                    message: promptForLLM,
                    model: selectedModel,
                    mode,
                    history: contextHistory.slice(-10),
                };
                if ((isSuggestionMode || isSummaryMode) && selectionRange) {
                    payload.context = {
                        kind: isSuggestionMode ? 'suggestion' : 'summary',
                        code: selectionCode,
                        fullFileContent: fullFileContent,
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
                    let suggestedCode = (typeof data?.suggestedCode === 'string' && data.suggestedCode) ||
                        replyText; // fallback: treat reply as code
                    // Strip markdown code blocks if present
                    suggestedCode = stripMarkdownCodeBlocks(suggestedCode);
                    suggestionStore.set(suggestionId, {
                        documentUri,
                        lineNumber: selectionRange.start.line,
                        replacement: suggestedCode,
                        selectionRange: {
                            start: { line: selectionRange.start.line, character: selectionRange.start.character },
                            end: { line: selectionRange.end.line, character: selectionRange.end.character },
                        },
                    });
                }
                const assistantMsg = {
                    id: `a-${Date.now()}`,
                    role: res.ok ? 'assistant' : 'system',
                    text: replyText,
                    ts: Date.now(),
                    mode,
                    suggestionId,
                };
                recordVisible(assistantMsg);
                if (assistantMsg.role === 'assistant') {
                    recordContext(assistantMsg);
                }
                webview.postMessage({
                    type: isSuggestionMode ? 'suggestion-receive' : 'chat-receive',
                    message: assistantMsg,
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
// Reset all session-local history (used on deactivate/restart).
function resetSessionHistory() {
    visibleHistory.length = 0;
    contextHistory.length = 0;
}
async function forwardPrecommitStatusIfExists(statusFile, webview) {
    try {
        const buf = await fs.promises.readFile(statusFile, 'utf8');
        if (buf === lastPrecommitStatusRaw) {
            return; // duplicate event; ignore
        }
        lastPrecommitStatusRaw = buf;
        const data = JSON.parse(buf);
        if (data && data.event === 'started') {
            webview.postMessage({ type: 'precommit-started', files: Array.isArray(data.files) ? data.files : [] });
            return;
        }
        if (data && typeof data.status === 'string') {
            if (data.status === 'OK') {
                webview.postMessage({ type: 'precommit-complete', status: 'success', message: 'Review OK', warnings: data.warnings || [] });
            }
            else if (data.status === 'FAILED') {
                webview.postMessage({ type: 'precommit-complete', status: 'failed', issues: data.issues || [], message: 'Issues found', warnings: data.warnings || [] });
            }
        }
    }
    catch {
        // ignore missing or malformed file
    }
}
async function findGitRoot(startPath) {
    if (!startPath)
        return undefined;
    return new Promise((resolve) => {
        const proc = cp.spawn('git', ['rev-parse', '--show-toplevel'], { cwd: startPath, stdio: ['ignore', 'pipe', 'pipe'] });
        let out = '';
        proc.stdout?.on('data', (d) => (out += d.toString()));
        proc.on('close', (code) => resolve(code === 0 && out.trim() ? out.trim() : undefined));
        proc.on('error', () => resolve(undefined));
    });
}
//# sourceMappingURL=view.js.map