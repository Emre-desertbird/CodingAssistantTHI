import * as vscode from 'vscode';
import { AssistantViewProvider, resetSessionHistory, setAssistantWebview } from './view';
import { togglePreCommitHook, disablePrecommitOnDeactivate } from './bus';
import { SERVER_BACKEND, LOCAL_BACKEND } from './config';
import * as fs from 'fs';
import * as path from 'path';

const CURRENT_HOOK_VERSION = '1.0.2';

export async function activate(context: vscode.ExtensionContext) {
  // Status bar indicator for backend health
  const statusBar = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 100);
  statusBar.text = '$(sync~spin) CAT: Checking...';
  statusBar.tooltip = 'Coding Assistant backend status';
  statusBar.show();
  context.subscriptions.push(statusBar);

  const setHealthy = (ok: boolean, message?: string) => {
    if (ok) {
      statusBar.text = '$(check) CAT';
      statusBar.tooltip = message || 'Backend connected';
      statusBar.color = undefined;
      statusBar.backgroundColor = undefined;
      // Auto-hide after 3 seconds if everything is OK
      setTimeout(() => {
        statusBar.hide();
      }, 3000);
    } else {
      statusBar.text = '$(warning) CAT: Backend offline';
      statusBar.tooltip = message || 'Backend unavailable - extension still works with limited features';
      statusBar.color = new vscode.ThemeColor('statusBarItem.warningForeground');
      statusBar.backgroundColor = new vscode.ThemeColor('statusBarItem.warningBackground');
      statusBar.show();
    }
  };
  
  // Periodic health check to clear error when backend comes back online
  const healthCheckInterval = setInterval(async () => {
    await pingBackendsThenSetStatus(setHealthy);
  }, 30000); // Check every 30 seconds
  context.subscriptions.push({ dispose: () => clearInterval(healthCheckInterval) });
  // Register the side view provider
  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider(
      'codingAssistant.view',
      new AssistantViewProvider(context)
    )
  );

  // Register a second sidebar view for chat-only UI (separate, draggable/minimizable)

  // Restore pre-commit toggle - sync from git config first (source of truth)
  const saved = context.workspaceState.get<boolean>('precommit.enabled');
  const gitConfigEnabled = await getGitConfigPrecommitState();
  
  // Priority: git config > workspaceState > default (true)
  let desired: boolean;
  if (gitConfigEnabled !== null) {
    desired = gitConfigEnabled;
    // Sync workspaceState to match git config
    await context.workspaceState.update('precommit.enabled', gitConfigEnabled);
  } else {
    desired = saved === undefined ? true : saved;
  }
  
  try {
    await togglePreCommitHook(desired, context, context.extensionPath);
    // Check and auto-update hook if needed
    await checkAndUpdateHookVersion(context, context.extensionPath);
    await pingBackendsThenSetStatus(setHealthy);
  } catch (err) {
    setHealthy(false, 'Backend initialization failed - extension working in offline mode');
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

async function pingBackendsThenSetStatus(setHealthy: (ok: boolean, message?: string) => void) {
  // Try server first, then local fallback; treat any success as healthy
  const serverUrl = `${SERVER_BACKEND}/health`;
  const localUrl = `${LOCAL_BACKEND}/health`;
  // Run both pings concurrently with short timeouts for snappy startup
  const [s, l] = await Promise.allSettled([
    ping(serverUrl, 1500),
    ping(localUrl, 1500)
  ]);
  const serverOk = s.status === 'fulfilled' && s.value;
  const localOk = l.status === 'fulfilled' && l.value;
  const ok = serverOk || localOk;
  
  if (ok) {
    const source = serverOk ? 'server' : 'local';
    setHealthy(true, `Connected to ${source} backend`);
  } else {
    setHealthy(false, 'Backend offline - extension works with limited features (commits still allowed)');
  }
}

async function getGitConfigPrecommitState(): Promise<boolean | null> {
  // Check if git config has pre-commit state set
  const workspaceRoot = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
  if (!workspaceRoot) return null;
  
  try {
    const cp = require('child_process');
    const result = cp.execSync('git config --get cat.precommit-enabled', { 
      cwd: workspaceRoot,
      encoding: 'utf8',
      stdio: ['pipe', 'pipe', 'ignore']
    });
    const value = result.trim();
    if (value === 'true') return true;
    if (value === 'false') return false;
    return null;
  } catch {
    return null; // Config not set
  }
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

async function checkAndUpdateHookVersion(context: vscode.ExtensionContext, extensionPath: string): Promise<void> {
  const workspaceRoot = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
  if (!workspaceRoot) return;

  const hookPath = path.join(workspaceRoot, '.git', 'hooks', 'pre-commit');
  
  // Check if hook exists
  if (!fs.existsSync(hookPath)) return;

  try {
    const hookContent = fs.readFileSync(hookPath, 'utf8');
    
    // Check if it's our managed hook
    if (!hookContent.includes('thiCodingAssistant managed pre-commit hook')) {
      return; // Not our hook, don't touch it
    }

    // Extract version from hook
    const versionMatch = hookContent.match(/# HOOK_VERSION=(\S+)/);
    const installedVersion = versionMatch ? versionMatch[1] : '1.0.0';

    // Compare versions
    if (installedVersion !== CURRENT_HOOK_VERSION) {
      console.log(`[CAT] Hook outdated (${installedVersion} → ${CURRENT_HOOK_VERSION}), auto-updating...`);
      
      // Reinstall hook by calling togglePreCommitHook with force
      const isEnabled = await getGitConfigPrecommitState();
      if (isEnabled) {
        await togglePreCommitHook(true, context, extensionPath);
        console.log('[CAT] Hook updated successfully');
      }
    }
  } catch (err) {
    console.error('[CAT] Failed to check/update hook version:', err);
  }
}
