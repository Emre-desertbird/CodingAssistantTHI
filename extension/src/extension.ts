import * as vscode from 'vscode';
import { AssistantViewProvider, resetSessionHistory, setAssistantWebview } from './view';
import { disablePrecommitOnDeactivate, togglePreCommitHook } from './bus';

export async function activate(context: vscode.ExtensionContext) {
  // Register the side view provider
  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider(
      'codingAssistant.view',
      new AssistantViewProvider(context)
    )
  );

  // Register a second sidebar view for chat-only UI (separate, draggable/minimizable)
  // Toolbar commands
  context.subscriptions.push(
    vscode.commands.registerCommand('codingassistant.run', () => {
      vscode.window.showInformationMessage('Run requested…');
      postToAssistant({ type: 'status', message: 'Running…' });
    }),
    vscode.commands.registerCommand('codingassistant.test', () => {
      vscode.window.showInformationMessage('Test requested…');
      postToAssistant({ type: 'status', message: 'Testing…' });
    }),
    vscode.commands.registerCommand('codingassistant.chat', async () => {
      const text = await vscode.window.showInputBox({ prompt: 'Message to AI' });
      if (text) postToAssistant({ type: 'chat', text });
    }),
    vscode.commands.registerCommand('codingassistant.applyAll', async () => {
      await vscode.commands.executeCommand('workbench.action.files.save');
      postToAssistant({ type: 'applyAll' });
    })
  );

  // Enable pre-commit hook by default on first activation
  const hasBeenActivated = context.workspaceState.get<boolean>('extension.hasBeenActivated');
  if (!hasBeenActivated) {
    await togglePreCommitHook(true, context);
    await context.workspaceState.update('extension.hasBeenActivated', true);
  }

  // Reveal the container so you see the view immediately
  vscode.commands.executeCommand('workbench.view.extension.thi-coding-assistant');

  // Keep the ref to webview in this module so commands can talk to it
  context.subscriptions.push({ dispose: () => setAssistantWebview(undefined) });
}

export function deactivate(context: vscode.ExtensionContext) {
  // Ensure managed pre-commit hook is cleaned up when the extension unloads
  void disablePrecommitOnDeactivate(context);
  resetSessionHistory();
}

let lastAssistantWebview: vscode.Webview | undefined;
export function setAssistantWebviewRef(wv: vscode.Webview | undefined) {
  lastAssistantWebview = wv;
}
function postToAssistant(message: unknown) {
  lastAssistantWebview?.postMessage(message);
}
