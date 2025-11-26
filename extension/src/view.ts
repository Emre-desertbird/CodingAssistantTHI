import * as vscode from 'vscode';
import { setAssistantWebviewRef } from './extension';

export class AssistantViewProvider implements vscode.WebviewViewProvider {
  constructor(private readonly ctx: vscode.ExtensionContext) {}

  resolveWebviewView(view: vscode.WebviewView) {
    const { webview } = view;

    webview.options = {
      enableScripts: true,
      localResourceRoots: [vscode.Uri.joinPath(this.ctx.extensionUri, 'media')]
    };

    const script = webview.asWebviewUri(
      vscode.Uri.joinPath(this.ctx.extensionUri, 'media', 'assets', 'rightview.js')
    );
    const style = webview.asWebviewUri(
      vscode.Uri.joinPath(this.ctx.extensionUri, 'media', 'assets', 'styles.css')
    );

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
    setAssistantWebviewRef(webview);
    webview.onDidReceiveMessage(async (msg) => {
      if (msg?.type !== 'chat-send') return;

      const userText: string = msg.message?.text ?? '';
      if (!userText.trim()) return;

  // Read URL from settings (or hardcode during dev)
      const cfg = vscode.workspace.getConfiguration();
      const url = cfg.get<string>('thiCodingAssistant.backendUrl', 'http://localhost:3000/chat');

      try {
        const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: userText }),
      });

      // Parse JSON leniently; treat unknown shape safely
      const data: any = await res.json().catch(() => ({}));
      const replyText: string =
        // MCP response structure: data.content.response
        (typeof data?.content?.response === 'string' && data.content.response) ||
        // Fallback alte Struktur
        (typeof data?.response === 'string' && data.response) ||
        (typeof data?.reply === 'string' && data.reply) ||
        (typeof data?.text === 'string' && data.text) ||
        (typeof data?.error === 'string' && data.error) ||
        (await res.text().catch(() => '')) ||
        '(No response)';

      webview.postMessage({
        type: 'chat-receive',
        message: {
          id: `a-${Date.now()}`,
          role: res.ok ? 'assistant' : 'system',
          text: res.ok ? replyText : `Backend error (${res.status}): ${replyText}`,
          ts: Date.now(),
        },
     });
     } catch (e: any) {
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

    view.onDidDispose(() => setAssistantWebviewRef(undefined));
  }
}

// Re-export used in extension.ts import (avoid circular import pitfalls)
export function setAssistantWebview(wv: vscode.Webview | undefined) {
  setAssistantWebviewRef(wv);
}
