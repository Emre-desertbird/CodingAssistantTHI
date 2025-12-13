import * as vscode from 'vscode';
import { setAssistantWebviewRef } from './extension';
import { wireWebviewMessaging } from './bus';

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
    // Wire centralized messaging (handles pre-commit toggle, etc.)
    wireWebviewMessaging(webview, this.ctx);

    webview.onDidReceiveMessage(async (msg) => {
      if (!msg || !msg.type) return;

      // Read URL from settings (or hardcode during dev)
      const cfg = vscode.workspace.getConfiguration();
      const baseUrl = cfg.get<string>('thiCodingAssistant.backendUrl', 'http://localhost:3000');
      
      // Handle fetch-models request
      if (msg?.type === 'fetch-models') {
        try {
          const modelsUrl = baseUrl.replace(/\/chat$|\/groq$/, '') + '/models';
          const res = await fetch(modelsUrl);
          const data: any = await res.json().catch(() => ({}));
          
          webview.postMessage({
            type: 'models-loaded',
            //models: data.models || [],
            source: data.source || 'unknown',
            default: data.default || '',
            warning: data.warning || null
          });
        } catch (e: any) {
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
        const newMode = msg.mode as string;
        const action = msg.action as string;
        
        // Call mode handler (add your logic in modeHandlers.ts)
        const { handleModeSwitch } = await import('./modeHandlers');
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

      if (msg.type !== 'chat-send') return;

      const userText: string = msg.message?.text ?? '';
      const selectedModel: string = msg.model ?? '';
      if (!userText.trim()) return;

      // Use /chat endpoint for Ollama with Groq fallback
      const chatUrl = baseUrl.replace(/\/groq$/, '') + '/chat';

      try {
        const res = await fetch(chatUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: userText, model: selectedModel }),
      });

      // Parse response safely
      const data: any = await res.json().catch(() => ({}));
      const replyText: string =
        (typeof data?.response === 'string' && data.response) ||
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
