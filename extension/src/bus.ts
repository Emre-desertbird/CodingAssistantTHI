import * as vscode from 'vscode';
import * as cp from 'child_process';
import * as path from 'path';

interface Suggestion {
  id: string;
  title: string;
  summary: string;
  diff?: string;
}

export type FromWebview =
  | { type: 'run' }
  | { type: 'test' }
  | { type: 'applyAll' }
  | { type: 'suggestion-action'; action: 'view' | 'accept' | 'reject'; suggestion: Suggestion }
  | { type: 'toggle-precommit'; enabled: boolean };

export type ToWebview =
  | { type: 'status'; message: string };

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
      case 'suggestion-action':
        switch (msg.action) {
          case 'view':
            vscode.window.showInformationMessage(`Viewing diff:\n${msg.suggestion.diff || 'No diff available'}`);
            break;
          case 'accept':
            // Here we'll later implement applying the suggestion via the backend
            vscode.window.showInformationMessage(`Accepting suggestion ${msg.suggestion.id}`);
            break;
          case 'reject':
            vscode.window.showInformationMessage(`Rejecting suggestion ${msg.suggestion.id}`);
            break;
        }
        break;
      case 'toggle-precommit':
        await togglePreCommitHook(msg.enabled, ctx);
        webview.postMessage({ type: 'status', message: `Pre-commit ${msg.enabled ? 'enabled' : 'disabled'}` } as ToWebview);
        break;
    }
  }, undefined, ctx.subscriptions);

  return onMsg;
}

// Demo that "Apply All" could aggregate edits from your model:
async function applyAllSampleEdit() {
  const editor = vscode.window.activeTextEditor;
  if (!editor) return;
  const edit = new vscode.WorkspaceEdit();
  const uri = editor.document.uri;
  edit.insert(uri, new vscode.Position(0, 0), '// [Assistant] Applied a fix\n');
  await vscode.workspace.applyEdit(edit);
  await editor.document.save();
}

// Toggle pre-commit hook on/off
export async function togglePreCommitHook(enabled: boolean, ctx: vscode.ExtensionContext) {
  const workspaceFolders = vscode.workspace.workspaceFolders;
  if (!workspaceFolders || workspaceFolders.length === 0) {
    vscode.window.showErrorMessage('No workspace folder found');
    return;
  }

  const rootPath = workspaceFolders[0].uri.fsPath;
  const preCommitConfigPath = path.join(rootPath, '.pre-commit-config.yaml');
  
  try {
    if (enabled) {
      // Install pre-commit hook
      await execCommand('git config --local core.hooksPath .git/hooks', rootPath);
      vscode.window.showInformationMessage('Pre-commit hook enabled');
    } else {
      // Disable pre-commit hook by setting hooks path to /dev/null
      await execCommand('git config --local core.hooksPath /dev/null', rootPath);
      vscode.window.showInformationMessage('Pre-commit hook disabled');
    }
    
    // Store the state in workspace settings
    ctx.workspaceState.update('precommit.enabled', enabled);
  } catch (error) {
    vscode.window.showErrorMessage(`Failed to toggle pre-commit: ${error}`);
  }
}

// Ensure pre-commit is disabled on extension deactivate (optional cleanup)
export async function disablePrecommitOnDeactivate(ctx: vscode.ExtensionContext) {
  const workspaceFolders = vscode.workspace.workspaceFolders;
  if (!workspaceFolders || workspaceFolders.length === 0) return;
  const rootPath = workspaceFolders[0].uri.fsPath;
  try {
    await execCommand('git config --local core.hooksPath /dev/null', rootPath);
    await ctx.workspaceState.update('precommit.enabled', false);
  } catch {
    // Best-effort cleanup; ignore errors
  }
}

function execCommand(command: string, cwd: string): Promise<string> {
  return new Promise((resolve, reject) => {
    cp.exec(command, { cwd }, (error, stdout, stderr) => {
      if (error) {
        reject(stderr || error.message);
      } else {
        resolve(stdout);
      }
    });
  });
}
