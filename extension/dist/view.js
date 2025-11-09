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
exports.ChatViewProvider = exports.AssistantViewProvider = void 0;
exports.setAssistantWebview = setAssistantWebview;
const vscode = __importStar(require("vscode"));
const extension_1 = require("./extension");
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
        view.onDidDispose(() => (0, extension_1.setAssistantWebviewRef)(undefined));
    }
}
exports.AssistantViewProvider = AssistantViewProvider;
// Re-export used in extension.ts import (avoid circular import pitfalls)
function setAssistantWebview(wv) {
    (0, extension_1.setAssistantWebviewRef)(wv);
}
// Chat-only view provider (separate sidebar view)
class ChatViewProvider {
    constructor(ctx) {
        this.ctx = ctx;
    }
    resolveWebviewView(view) {
        const { webview } = view;
        webview.options = {
            enableScripts: true,
            localResourceRoots: [vscode.Uri.joinPath(this.ctx.extensionUri, 'media')]
        };
        // Use the panel bundle (built to media/assets/panel.js) to mount the chat-only app
        const script = webview.asWebviewUri(vscode.Uri.joinPath(this.ctx.extensionUri, 'media', 'assets', 'panel.js'));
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
        // (Optional) expose this webview — reuse same setter so commands can post to last webview
        (0, extension_1.setAssistantWebviewRef)(webview);
        view.onDidDispose(() => (0, extension_1.setAssistantWebviewRef)(undefined));
    }
}
exports.ChatViewProvider = ChatViewProvider;
//# sourceMappingURL=view.js.map