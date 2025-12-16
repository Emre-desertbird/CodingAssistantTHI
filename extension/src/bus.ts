import * as vscode from 'vscode';
import * as path from 'path';
import * as fs from 'fs';
import * as cp from 'child_process';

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

export type ToWebview = { type: 'status'; message: string };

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

async function applyAllSampleEdit() {
  const editor = vscode.window.activeTextEditor;
  if (!editor) return;
  const edit = new vscode.WorkspaceEdit();
  const uri = editor.document.uri;
  edit.insert(uri, new vscode.Position(0, 0), '// [Assistant] Applied a fix\n');
  await vscode.workspace.applyEdit(edit);
  await editor.document.save();
}

const HOOK_HEADER = '# thiCodingAssistant managed pre-commit hook';

export async function togglePreCommitHook(enabled: boolean, ctx: vscode.ExtensionContext) {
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
  try {
    if (enabled) {
      await enableManagedHook({ rootPath: gitRoot, hookPath });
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
      await disableManagedHook({ hookPath });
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
  await disableManagedHook({ hookPath });
  // Explicitly disable for the repo so no lingering checks occur post-close
  try {
    await runGitCommand(gitRoot, ['config', 'cat.precommit-enabled', 'false']);
  } catch {
    // Best effort; ignore errors
  }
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

async function enableManagedHook(opts: { rootPath: string; hookPath: string }) {
  const { hookPath } = opts;
  await fs.promises.mkdir(path.dirname(hookPath), { recursive: true });
  if (await fileExists(hookPath)) {
    const existing = await fs.promises.readFile(hookPath, 'utf8');
    if (!existing.includes(HOOK_HEADER)) throw new Error('A pre-commit hook already exists and is not managed by thiCodingAssistant.');
  }
  const hookScript = buildHookScript();
  await fs.promises.writeFile(hookPath, hookScript, { encoding: 'utf8' });
  await fs.promises.chmod(hookPath, 0o755);
}

async function disableManagedHook(opts: { hookPath: string }) {
  const { hookPath } = opts;
  if (await fileExists(hookPath)) {
    const existing = await fs.promises.readFile(hookPath, 'utf8');
    if (existing.includes(HOOK_HEADER)) await fs.promises.unlink(hookPath);
  }
}

function buildHookScript(): string {
  return `#!/bin/sh
${HOOK_HEADER}

# Debug: Log hook execution
echo "[HOOK] Pre-commit hook starting..." >&2
echo "[HOOK] PWD: $PWD" >&2
echo "[HOOK] GIT_DIR: $GIT_DIR" >&2

# Try to find git root: GIT_DIR env var (set by git), or search manually
GIT_ROOT=""

if [ -n "$GIT_DIR" ] && [ -d "$GIT_DIR" ]; then
  if [ -d "$GIT_DIR/.." ]; then
    GIT_ROOT=$(cd "$GIT_DIR/.." && pwd)
    echo "[HOOK] Found git root via GIT_DIR: $GIT_ROOT" >&2
  fi
fi

if [ -z "$GIT_ROOT" ]; then
  GIT_ROOT=$(git rev-parse --show-toplevel 2>/dev/null)
  if [ $? -eq 0 ] && [ -n "$GIT_ROOT" ]; then
    echo "[HOOK] Found git root via git command: $GIT_ROOT" >&2
  else
    GIT_ROOT=""
  fi
fi

if [ -z "$GIT_ROOT" ]; then
  echo "[HOOK] Searching for .git directory..." >&2
  CURRENT_DIR="$PWD"
  for i in 1 2 3 4 5 6 7 8 9 10; do
    if [ -d "$CURRENT_DIR/.git" ]; then
      GIT_ROOT="$CURRENT_DIR"
      echo "[HOOK] Found .git at: $GIT_ROOT" >&2
      break
    fi
    PARENT=$(dirname "$CURRENT_DIR")
    if [ "$PARENT" = "$CURRENT_DIR" ]; then
      break
    fi
    CURRENT_DIR="$PARENT"
  done
fi

if [ -z "$GIT_ROOT" ] || [ ! -d "$GIT_ROOT/.git" ]; then
  echo "[HOOK] Error: Could not find git repository (.git directory)" >&2
  exit 0
fi

echo "[HOOK] Git root: $GIT_ROOT" >&2

cd "$GIT_ROOT" || exit 0
export GIT_WORK_TREE="$GIT_ROOT"
export GIT_DIR="$GIT_ROOT/.git"

HOOK_ENABLED=$(git config --file "$GIT_ROOT/.git/config" --get cat.precommit-enabled 2>/dev/null)
echo "[HOOK] Git config cat.precommit-enabled: '$HOOK_ENABLED'" >&2
if [ "$HOOK_ENABLED" != "true" ]; then
  echo "[HOOK] Pre-commit disabled - allowing commit" >&2
  exit 0
fi

STAGED_FILES=$(git diff --cached --name-only --diff-filter=ACMRT)
if [ -z "$STAGED_FILES" ]; then
  echo "[HOOK] No staged files to review" >&2
  exit 0
fi

echo "[HOOK] Staged files: $STAGED_FILES" >&2

PY_CMD=
if command -v py >/dev/null 2>&1; then
  PY_CMD=py
  echo "[HOOK] Using py interpreter" >&2
elif command -v python3 >/dev/null 2>&1; then
  PY_CMD=python3
  echo "[HOOK] Using python3 interpreter" >&2
elif command -v python >/dev/null 2>&1; then
  PY_CMD=python
  echo "[HOOK] Using python interpreter" >&2
else
  echo "[HOOK] Python interpreter not found (tried: py, python3, python)." >&2
  exit 0
fi

echo "[HOOK] Running: $PY_CMD $GIT_ROOT/backend/llm-review.py $STAGED_FILES" >&2
export CAT_GIT_ROOT="$GIT_ROOT"
"$PY_CMD" "$GIT_ROOT/backend/llm-review.py" $STAGED_FILES
STATUS=$?
echo "[HOOK] Python script exited with status: $STATUS" >&2
if [ $STATUS -ne 0 ]; then
  echo "Pre-commit LLM review failed."
  exit $STATUS
fi
exit 0
`;
}

async function fileExists(p: string): Promise<boolean> {
  try {
    await fs.promises.access(p, fs.constants.F_OK);
    return true;
  } catch {
    return false;
  }
}
