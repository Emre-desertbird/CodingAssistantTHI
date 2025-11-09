import * as vscode from 'vscode';

export type FromWebview =
  | { type: 'chat'; text: string }
  | { type: 'run' }
  | { type: 'test' }
  | { type: 'applyAll' };

export type ToWebview =
  | { type: 'status'; message: string }
  | { type: 'chat-reply'; text: string }
  | { type: 'suggestions'; items: Array<{ id: string; title: string }> };

export function wireWebviewMessaging(webview: vscode.Webview, ctx: vscode.ExtensionContext) {
  const onMsg = webview.onDidReceiveMessage(async (msg: FromWebview) => {
    switch (msg.type) {
      case 'run':
        vscode.window.showInformationMessage('Run triggered');
        webview.postMessage({ type: 'status', message: 'Running…' } as ToWebview);
        break;
      case 'test':
        vscode.window.showInformationMessage('Test triggered');
        webview.postMessage({ type: 'status', message: 'Testing…' } as ToWebview);
        break;
      case 'applyAll':
        await applyAllSampleEdit();
        webview.postMessage({ type: 'status', message: 'Applied all.' } as ToWebview);
        break;
      case 'chat':
        webview.postMessage({ type: 'chat-reply', text: `Echo: ${msg.text}` } as ToWebview);
        break;
    }
  }, undefined, ctx.subscriptions);

  return onMsg;
}

// Demo that “Apply All” could aggregate edits from your model:
async function applyAllSampleEdit() {
  const editor = vscode.window.activeTextEditor;
  if (!editor) return;
  const edit = new vscode.WorkspaceEdit();
  const uri = editor.document.uri;
  edit.insert(uri, new vscode.Position(0, 0), '// [Assistant] Applied a fix\n');
  await vscode.workspace.applyEdit(edit);
  await editor.document.save();
}
