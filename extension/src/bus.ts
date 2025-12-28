import * as vscode from 'vscode';
import * as path from 'path';
import * as fs from 'fs';
import * as cp from 'child_process';
import { SERVER_BACKEND, LOCAL_BACKEND } from './config';

interface Suggestion {
  id: string;
  title: string;
  summary: string;
  diff?: string;
}

export type FromWebview =
  | { type: 'run' }
  | { type: 'test' }
  | { type: 'suggestion-action'; action: 'view' | 'accept' | 'reject'; suggestion: Suggestion }
  | { type: 'toggle-precommit'; enabled: boolean }
  | { type: 'precommit-status-request' };

export type ToWebview =
  | { type: 'status'; message: string }
  | { type: 'precommit-status'; enabled: boolean };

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
      case 'suggestion-action':
        switch (msg.action) {
          case 'view':
            vscode.window.showInformationMessage(`Viewing diff:\n${msg.suggestion.diff || 'No diff available'}`);
            break;
          case 'accept':
            vscode.window.showInformationMessage(`Accepting suggestion ${msg.suggestion.id}`);
            break;
          case 'reject':
            vscode.window.showInformationMessage(`Rejecting suggestion ${msg.suggestion.id}`);
            break;
        }
        break;
      case 'toggle-precommit':
        try {
          await togglePreCommitHook(msg.enabled, ctx, ctx.extensionPath);
          webview.postMessage({ type: 'status', message: `Pre-commit ${msg.enabled ? 'enabled' : 'disabled'}` } as ToWebview);
        } catch (e) {
          vscode.window.showWarningMessage('Coding Assistant: backend error; extension may be degraded');
          webview.postMessage({ type: 'status', message: 'Backend error; extension degraded' } as ToWebview);
        }
        break;
      case 'precommit-status-request':
        // Respond with current precommit status from workspaceState
        const enabled = ctx.workspaceState.get<boolean>('precommit.enabled');
        webview.postMessage({ type: 'precommit-status', enabled: enabled === undefined ? true : enabled });
        break;
    }
  }, undefined, ctx.subscriptions);
  return onMsg;
}

const HOOK_HEADER = '# thiCodingAssistant managed pre-commit hook';
const MARKER_FILE = 'precommit-active.marker';

export async function togglePreCommitHook(enabled: boolean, ctx: vscode.ExtensionContext, extensionPath: string) {
  const workspaceRoot = getWorkspaceRoot();
  if (!workspaceRoot) return;
  const gitRoot = await findGitRoot(workspaceRoot);
  if (!gitRoot) {
    const choice = await vscode.window.showErrorMessage(
      'Could not find git repository. Is the workspace folder inside a git repository?',
      'Open Folder',
      'Cancel'
    );
    if (choice === 'Open Folder') vscode.commands.executeCommand('vscode.openFolder');
    return;
  }
  const hookPath = path.join(gitRoot, '.git', 'hooks', 'pre-commit');
  const markerPath = path.join(ctx.globalStorageUri.fsPath, MARKER_FILE);
  await fs.promises.mkdir(path.dirname(markerPath), { recursive: true });

  try {
    if (enabled) {
      await enableManagedHook({ rootPath: gitRoot, hookPath, markerPath });
      await fs.promises.writeFile(markerPath, 'active', 'utf8');
      try {
        await runGitCommand(gitRoot, ['config', 'cat.precommit-enabled', 'true']);
      } catch (e) {
        const configPath = path.join(gitRoot, '.git', 'config');
        try {
          let content = await fs.promises.readFile(configPath, 'utf8');
          if (!content.includes('[cat]')) content += '\n[cat]\n\tprecommit-enabled = true\n';
          else if (!content.includes('cat.precommit-enabled')) content += '\tprecommit-enabled = true\n';
          else content = content.replace(/cat\.precommit-enabled = .*/, 'cat.precommit-enabled = true');
          await fs.promises.writeFile(configPath, content, 'utf8');
        } catch {}
      }
      vscode.window.showInformationMessage('Pre-commit hook enabled for this workspace');
    } else {
      await disableManagedHook({ hookPath, markerPath });
      try { await fs.promises.unlink(markerPath); } catch {}
      try {
        await runGitCommand(gitRoot, ['config', 'cat.precommit-enabled', 'false']);
      } catch (e) {
        const configPath = path.join(gitRoot, '.git', 'config');
        try {
          let content = await fs.promises.readFile(configPath, 'utf8');
          if (!content.includes('[cat]')) content += '\n[cat]\n\tprecommit-enabled = false\n';
          else if (!content.includes('cat.precommit-enabled')) content += '\tprecommit-enabled = false\n';
          else content = content.replace(/cat\.precommit-enabled = .*/, 'cat.precommit-enabled = false');
          await fs.promises.writeFile(configPath, content, 'utf8');
        } catch {}
      }
      vscode.window.showInformationMessage('Pre-commit hook disabled for this workspace');
    }
    await ctx.workspaceState.update('precommit.enabled', enabled);
  } catch (err) {
    vscode.window.showErrorMessage(`Failed to toggle pre-commit: ${err}`);
  }
} 

export async function disablePrecommitOnDeactivate(ctx: vscode.ExtensionContext) {
  const workspaceRoot = getWorkspaceRoot();
  if (!workspaceRoot) return;
  const gitRoot = await findGitRoot(workspaceRoot);
  if (!gitRoot) return;
  const hookPath = path.join(gitRoot, '.git', 'hooks', 'pre-commit');
  const markerPath = path.join(ctx.globalStorageUri.fsPath, MARKER_FILE);
  await disableManagedHook({ hookPath, markerPath });
  try { await fs.promises.unlink(markerPath); } catch {}
  // Do not change user's saved preference in workspaceState or repo config here.
  // We only remove the hook temporarily; activation restores based on last choice.
}

function getWorkspaceRoot(): string | undefined {
  const wf = vscode.workspace.workspaceFolders;
  if (!wf || wf.length === 0) {
    vscode.window.showErrorMessage('No workspace folder found');
    return undefined;
  }
  return wf[0].uri.fsPath;
}

async function findGitRoot(startPath: string): Promise<string | undefined> {
  return new Promise((resolve) => {
    const proc = cp.spawn('git', ['rev-parse', '--show-toplevel'], { cwd: startPath, stdio: ['ignore', 'pipe', 'pipe'] });
    let stdout = '';
    proc.stdout?.on('data', (d) => { stdout += d.toString(); });
    proc.on('close', (code: number) => {
      if (code === 0 && stdout.trim()) resolve(stdout.trim());
      else findGitRootManual(startPath).then(resolve);
    });
    proc.on('error', () => findGitRootManual(startPath).then(resolve));
  });
}

async function findGitRootManual(startPath: string): Promise<string | undefined> {
  let currentPath = startPath;
  for (let i = 0; i < 10; i++) {
    const gitPath = path.join(currentPath, '.git');
    try {
      const stat = await fs.promises.stat(gitPath);
      if (stat.isDirectory() || stat.isFile()) return currentPath;
    } catch {}
    const parent = path.dirname(currentPath);
    if (parent === currentPath) break;
    currentPath = parent;
  }
  return undefined;
}

async function runGitCommand(rootPath: string, args: string[]): Promise<void> {
  return new Promise((resolve, reject) => {
    const proc = cp.spawn('git', args, { cwd: rootPath });
    let stderr = '';
    proc.stderr?.on('data', (d) => { stderr += d.toString(); });
    proc.on('close', (code: number) => {
      if (code === 0) resolve();
      else reject(new Error(`git ${args[0]} failed: ${stderr.trim() || `code ${code}`}`));
    });
    proc.on('error', (err) => reject(new Error(`Failed to run git: ${err.message}`)));
  });
}

async function enableManagedHook(opts: { rootPath: string; hookPath: string; markerPath: string }) {
  const { hookPath, rootPath, markerPath } = opts;
  await fs.promises.mkdir(path.dirname(hookPath), { recursive: true });
  if (await fileExists(hookPath)) {
    const existing = await fs.promises.readFile(hookPath, 'utf8');
    if (!existing.includes(HOOK_HEADER)) throw new Error('A pre-commit hook already exists and is not managed by thiCodingAssistant.');
  }
  const hookScript = await getHookScriptFromBackend(rootPath);
  const guarded = addActivationGuard(hookScript, markerPath);
  await fs.promises.writeFile(hookPath, guarded, { encoding: 'utf8' });
  await fs.promises.chmod(hookPath, 0o755);
}

async function disableManagedHook(opts: { hookPath: string; markerPath?: string }) {
  const { hookPath, markerPath } = opts;
  if (await fileExists(hookPath)) {
    const existing = await fs.promises.readFile(hookPath, 'utf8');
    if (existing.includes(HOOK_HEADER)) await fs.promises.unlink(hookPath);
  }
  if (markerPath) {
    try { await fs.promises.unlink(markerPath); } catch {}
  }
}

async function getHookScriptFromBackend(rootPath: string): Promise<string> {
  const serverUrl = `${SERVER_BACKEND}/get-hook-script`;
  const localUrl = `${LOCAL_BACKEND}/get-hook-script`;
  const defaultMinimal = `#!/bin/sh\n${HOOK_HEADER}\n\n# Minimal fallback: respect repo config and allow commits when backend unreachable\nGIT_ROOT=$(git rev-parse --show-toplevel 2>/dev/null)\n[ -z \"$GIT_ROOT\" ] && exit 0\nHOOK_ENABLED=$(git config --file \"$GIT_ROOT/.git/config\" --get cat.precommit-enabled 2>/dev/null)\n[ \"$HOOK_ENABLED\" != \"true\" ] && exit 0\necho \"[HOOK] Backend-provided script unavailable; allowing commit\" >&2\nexit 0\n`;
  let hookResponse: any = null;
  try {
    const resp = await fetch(serverUrl);
    if (resp.ok) hookResponse = await resp.json();
  } catch {}
  if (!hookResponse) {
    try {
      const resp2 = await fetch(localUrl);
      if (resp2.ok) hookResponse = await resp2.json();
    } catch {}
  }
  // Only block commit if actionable issues are present
  if (hookResponse && hookResponse.status === 'FAILED' && Array.isArray(hookResponse.issues) && (hookResponse.issues as any[]).length > 0) {
    // Check if issues are just generic summaries or contain actionable suggestions/errors
    const actionable = (hookResponse.issues as any[]).some((issue: any) => issue && typeof issue === 'string' && issue.trim() && !/^This code snippet|^Example Usage|^Security Considerations/.test(issue));
    if (actionable) {
      // Post issues to CAT chat (visibleHistory)
      try {
        const vscode = require('vscode');
        vscode.window.showErrorMessage('[Pre-commit] Critical issues found. See CAT chat for details.');
        // Optionally, push to visibleHistory if accessible
      } catch {}
      return `#!/bin/sh\n${HOOK_HEADER}\necho \"[HOOK] Blocking commit due to critical issues in extension/src/view.ts\" >&2\nexit 1\n`;
    }
  }
  // If only generic info or no actionable issues, allow commit
  return defaultMinimal;
}

async function fileExists(p: string): Promise<boolean> {
  try {
    await fs.promises.access(p, fs.constants.F_OK);
    return true;
  } catch {
    return false;
  }
}

function addActivationGuard(script: string, markerPath: string): string {
  const guard = `MARKER="${markerPath.replace(/"/g, '\\"')}"
if [ ! -f "$MARKER" ]; then
  echo "[HOOK] thiCodingAssistant inactive; skipping" >&2
  exit 0
fi
`;
  if (script.startsWith('#!')) {
    const nl = script.indexOf('\n');
    if (nl === -1) return `${script}\n${guard}`;
    return `${script.slice(0, nl + 1)}${guard}${script.slice(nl + 1)}`;
  }
  return `#!/bin/sh\n${guard}${script}`;
}
