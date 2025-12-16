import * as vscode from 'vscode';
import { AssistantViewProvider, resetSessionHistory, setAssistantWebview } from './view';
import { togglePreCommitHook, disablePrecommitOnDeactivate } from './bus';
import { SERVER_BACKEND, LOCAL_BACKEND } from './config';

export async function activate(context: vscode.ExtensionContext) {
  // Status bar indicator for simple failsafe signaling
  const statusBar = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 100);
  statusBar.text = 'Coding Assistant: OK';
  statusBar.tooltip = 'Coding Assistant backend status';
  statusBar.show();
  context.subscriptions.push(statusBar);

  const setHealthy = (ok: boolean) => {
    statusBar.text = ok ? 'Coding Assistant: OK' : 'Coding Assistant: ERROR';
    statusBar.color = ok ? undefined : new vscode.ThemeColor('errorForeground');
  };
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

  // Restore pre-commit toggle from workspace state (default: enabled)
  const saved = context.workspaceState.get<boolean>('precommit.enabled');
  const desired = saved === undefined ? true : saved;
  try {
    await togglePreCommitHook(desired, context, context.extensionPath);
    await pingBackendsThenSetStatus(setHealthy);
  } catch (err) {
    setHealthy(false);
    vscode.window.showWarningMessage('Coding Assistant: backend error during initialization');
  }

  // Reveal the container so you see the view immediately
  vscode.commands.executeCommand('workbench.view.extension.thi-coding-assistant');

  // Keep the ref to webview in this module so commands can talk to it
  context.subscriptions.push({ dispose: () => setAssistantWebview(undefined) });
}

export function deactivate(context: vscode.ExtensionContext) {
  // Remove managed hook on deactivate/uninstall; setting will restore on next activate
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

async function pingBackendsThenSetStatus(setHealthy: (ok: boolean) => void) {
  // Try server first, then local fallback; treat any success as healthy
  const serverUrl = `${SERVER_BACKEND}/health`;
  const localUrl = `${LOCAL_BACKEND}/health`;
  // Run both pings concurrently with short timeouts for snappy startup
  const [s, l] = await Promise.allSettled([
    ping(serverUrl, 1500),
    ping(localUrl, 1500)
  ]);
  const ok = (s.status === 'fulfilled' && s.value) || (l.status === 'fulfilled' && l.value);
  setHealthy(ok);
}

async function ping(url: string, timeoutMs = 1500): Promise<boolean> {
  try {
    const ac = new AbortController();
    const t = setTimeout(() => ac.abort(), timeoutMs);
    const resp = await fetch(url, { method: 'GET', signal: ac.signal });
    clearTimeout(t);
    return resp.ok;
  } catch {
    return false;
  }
}
