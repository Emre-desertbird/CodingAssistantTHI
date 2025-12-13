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
        // Wire centralized messaging (handles pre-commit toggle, etc.)
        (0, bus_1.wireWebviewMessaging)(webview, this.ctx);
        webview.onDidReceiveMessage(async (msg) => {
            if (!msg || !msg.type)
                return;
            // Read URL from settings (or hardcode during dev)
            const cfg = vscode.workspace.getConfiguration();
            const baseUrl = cfg.get('thiCodingAssistant.backendUrl', 'http://localhost:3000');
            // Handle fetch-models request
            if (msg?.type === 'fetch-models') {
                try {
                    const modelsUrl = baseUrl.replace(/\/chat$|\/groq$/, '') + '/models';
                    const res = await fetch(modelsUrl);
                    const data = await res.json().catch(() => ({}));
                    webview.postMessage({
                        type: 'models-loaded',
                        //models: data.models || [],
                        source: data.source || 'unknown',
                        default: data.default || '',
                        warning: data.warning || null
                    });
                }
                catch (e) {
                    // Provide a minimal client-side fallback model so UI always has at least one option
                    const fallback = {
                        name: 'qwen/qwen3-32b',
                        parameter_size: '32B'
                    };
                    webview.postMessage({
                        type: 'models-loaded',
                        source: 'fallback',
                        default: 'qwen/qwen3-32b',
                        warning: `Failed to load models: ${e?.message || String(e)}`
                    });
                }
                return;
            }
            // Handle mode changes from webview
            if (msg.type === 'mode-action') {
                const newMode = msg.mode;
                const action = msg.action;
                // Call mode handler (add your logic in modeHandlers.ts)
                const { handleModeSwitch } = await Promise.resolve().then(() => __importStar(require('./modeHandlers')));
                await handleModeSwitch(newMode, this.ctx);
                console.log(`[Mode Action] action=${action}, mode=${newMode}`);
                vscode.window.showInformationMessage(`Switched to ${newMode} mode`);
                // Send response back to webview
                webview.postMessage({
                    type: 'mode-result',
                    ok: true,
                    action,
                    mode: newMode,
                    result: { message: `Mode switched to ${newMode}` },
                });
                return;
            }
            if (msg.type !== 'chat-send')
                return;
            const userText = msg.message?.text ?? '';
            const selectedModel = msg.model ?? '';
            if (!userText.trim())
                return;
            // Use /chat endpoint for Ollama with Groq fallback
            const chatUrl = baseUrl.replace(/\/groq$/, '') + '/chat';
            try {
                const res = await fetch(chatUrl, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ message: userText, model: selectedModel }),
                });
                // Parse response safely
                const data = await res.json().catch(() => ({}));
                const replyText = (typeof data?.response === 'string' && data.response) ||
                    (typeof data?.reply === 'string' && data.reply) ||
                    (typeof data?.text === 'string' && data.text) ||
                    (typeof data?.error === 'string' && data.error) ||
                    (await res.text().catch(() => '')) ||
                    '(No response)';
                // Add source info to the response
                const source = data?.source || 'unknown';
                const modelUsed = data?.model || selectedModel;
                webview.postMessage({
                    type: 'chat-receive',
                    message: {
                        id: `a-${Date.now()}`,
                        role: res.ok ? 'assistant' : 'system',
                        text: res.ok ? replyText : `Backend error (${res.status}): ${replyText}`,
                        ts: Date.now(),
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