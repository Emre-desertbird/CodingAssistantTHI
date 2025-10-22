"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.activate = activate;
exports.deactivate = deactivate;
const vscode = require("vscode");
let lastVisible = false;
function activate(context) {
    const provider = new ChatViewProvider(context);
    context.subscriptions.push(vscode.window.registerWebviewViewProvider('miniChatView', provider), vscode.commands.registerCommand('miniChat.open', async () => {
        await vscode.commands.executeCommand('workbench.view.extension.miniChat');
    }), vscode.commands.registerCommand('miniChat.toggle', async () => {
        if (provider.visible) {
            await vscode.commands.executeCommand('workbench.action.closeSidebar');
        }
        else {
            await vscode.commands.executeCommand('workbench.view.extension.miniChat');
        }
    }));
}
function deactivate() { }
class ChatViewProvider {
    constructor(context) {
        this.context = context;
        this.visible = false;
    }
    async resolveWebviewView(webviewView) {
        this.view = webviewView;
        const backendUrl = vscode.workspace.getConfiguration().get('miniChat.backendUrl') ?? '';
        webviewView.webview.options = { enableScripts: true };
        webviewView.onDidChangeVisibility(() => {
            this.visible = webviewView.visible;
            lastVisible = this.visible;
        });
        webviewView.webview.html = await this.getHtml(webviewView.webview, backendUrl);
    }
    async getHtml(webview, backendUrl) {
        const mediaDir = vscode.Uri.joinPath(this.context.extensionUri, 'media');
        const htmlPath = vscode.Uri.joinPath(mediaDir, 'index.html');
        const raw = await vscode.workspace.fs.readFile(htmlPath);
        const scriptUri = webview.asWebviewUri(vscode.Uri.joinPath(mediaDir, 'main.js'));
        const nonce = String(Math.random()).slice(2);
        let connect = 'https:';
        try {
            if (backendUrl)
                connect = new URL(backendUrl).origin;
        }
        catch { }
        const csp = [
            "default-src 'none'",
            `img-src ${webview.cspSource} https:`,
            `style-src ${webview.cspSource} 'unsafe-inline'`,
            `script-src 'nonce-${nonce}'`,
            `connect-src ${connect}`
        ].join('; ');
        let html = new TextDecoder('utf-8').decode(raw);
        html = html.replace(/{{csp}}/g, csp)
            .replace(/{{scriptUri}}/g, String(scriptUri))
            .replace(/{{nonce}}/g, nonce)
            .replace(/{{backendUrl}}/g, backendUrl);
        return html;
    }
}
//# sourceMappingURL=extension.js.map