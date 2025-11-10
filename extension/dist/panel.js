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
exports.CodingAssistantPanel = void 0;
const vscode = __importStar(require("vscode"));
const bus_1 = require("./bus");
class CodingAssistantPanel {
    static createOrShow(context) {
        const column = vscode.window.activeTextEditor?.viewColumn ?? vscode.ViewColumn.One;
        if (CodingAssistantPanel.current) {
            CodingAssistantPanel.current.panel.reveal(column);
            return;
        }
        const panel = vscode.window.createWebviewPanel('codingAssistant.panel', // <-- matches menus.editor/title when-clause
        'Coding Assistant', column, {
            enableScripts: true,
            retainContextWhenHidden: true,
            localResourceRoots: [vscode.Uri.joinPath(context.extensionUri, 'media')]
        });
        CodingAssistantPanel.current = new CodingAssistantPanel(panel, context);
    }
    constructor(panel, context) {
        this.disposables = [];
        this.panel = panel;
        const { webview } = this.panel;
        webview.html = getHtml(webview, context);
        (0, bus_1.wireWebviewMessaging)(webview, context);
        this.panel.onDidDispose(() => this.dispose(), null, this.disposables);
    }
    dispose() {
        CodingAssistantPanel.current = undefined;
        while (this.disposables.length)
            this.disposables.pop()?.dispose();
    }
}
exports.CodingAssistantPanel = CodingAssistantPanel;
function getHtml(webview, ctx) {
    const scriptUri = webview.asWebviewUri(vscode.Uri.joinPath(ctx.extensionUri, 'media', 'assets', 'panel.js'));
    const styleUri = webview.asWebviewUri(vscode.Uri.joinPath(ctx.extensionUri, 'media', 'assets', 'panel.css'));
    const csp = [
        `default-src 'none'`,
        `img-src ${webview.cspSource} https: data:`,
        `style-src ${webview.cspSource}`,
        `script-src 'nonce-XYZ'`,
        `font-src ${webview.cspSource}`
    ].join('; ');
    return /* html */ `
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="UTF-8" />
      <meta http-equiv="Content-Security-Policy" content="${csp}" />
      <meta name="viewport" content="width=device-width, initial-scale=1.0" />
      <link href="${styleUri}" rel="stylesheet" />
      <title>Coding Assistant</title>
    </head>
    <body>
      <div id="app"></div>
      <script nonce="XYZ">
        const vscode = acquireVsCodeApi();
        window.__vscode__ = vscode;
      </script>
      <script nonce="XYZ" type="module" src="${scriptUri}"></script>
    </body>
    </html>
  `;
}
//# sourceMappingURL=panel.js.map