import * as vscode from 'vscode';
import * as path from 'path';
import * as fs from 'fs';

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

const HOOK_HEADER = '# thiCodingAssistant managed pre-commit hook';
const MARKER_NAME = '.llm-precommit-enabled';

// Toggle pre-commit hook on/off (managed per-workspace)
export async function togglePreCommitHook(enabled: boolean, ctx: vscode.ExtensionContext) {
  const rootPath = getWorkspaceRoot();
  if (!rootPath) return;

  const hookPath = path.join(rootPath, '.git', 'hooks', 'pre-commit');
  const markerPath = path.join(rootPath, '.vscode', MARKER_NAME);

  try {
    if (enabled) {
      await enableManagedHook({ rootPath, hookPath, markerPath });
      vscode.window.showInformationMessage('Pre-commit hook enabled for this workspace');
    } else {
      await disableManagedHook({ hookPath, markerPath });
      vscode.window.showInformationMessage('Pre-commit hook disabled for this workspace');
    }

    await ctx.workspaceState.update('precommit.enabled', enabled);
  } catch (error) {
    vscode.window.showErrorMessage(`Failed to toggle pre-commit: ${error}`);
  }
}

export async function disablePrecommitOnDeactivate(ctx: vscode.ExtensionContext) {
  const enabled = ctx.workspaceState.get<boolean>('precommit.enabled');
  if (!enabled) return;
  const rootPath = getWorkspaceRoot();
  if (!rootPath) return;
  const hookPath = path.join(rootPath, '.git', 'hooks', 'pre-commit');
  const markerPath = path.join(rootPath, '.vscode', MARKER_NAME);
  await disableManagedHook({ hookPath, markerPath });
  await ctx.workspaceState.update('precommit.enabled', false);
}

function getWorkspaceRoot(): string | undefined {
  const workspaceFolders = vscode.workspace.workspaceFolders;
  if (!workspaceFolders || workspaceFolders.length === 0) {
    vscode.window.showErrorMessage('No workspace folder found');
    return undefined;
  }
  return workspaceFolders[0].uri.fsPath;
}

async function enableManagedHook(opts: { rootPath: string; hookPath: string; markerPath: string }) {
  const { rootPath, hookPath, markerPath } = opts;
  await fs.promises.mkdir(path.dirname(hookPath), { recursive: true });
  await fs.promises.mkdir(path.dirname(markerPath), { recursive: true });

  if (await fileExists(hookPath)) {
    const existing = await fs.promises.readFile(hookPath, 'utf8');
    if (!existing.includes(HOOK_HEADER)) {
      throw new Error('A pre-commit hook already exists and is not managed by thiCodingAssistant.');
    }
  }

  const hookScript = buildHookScript();
  await fs.promises.writeFile(hookPath, hookScript, { encoding: 'utf8' });
  await fs.promises.chmod(hookPath, 0o755);
  await fs.promises.writeFile(markerPath, 'enabled', { encoding: 'utf8' });
}

async function disableManagedHook(opts: { hookPath: string; markerPath: string }) {
  const { hookPath, markerPath } = opts;
  if (await fileExists(hookPath)) {
    const existing = await fs.promises.readFile(hookPath, 'utf8');
    if (existing.includes(HOOK_HEADER)) {
      await fs.promises.unlink(hookPath);
    }
  }
  if (await fileExists(markerPath)) {
    await fs.promises.unlink(markerPath);
  }
}

function buildHookScript(): string {
  return `#!/bin/sh\n${HOOK_HEADER}\n\n# Debug: Log hook execution\necho "[HOOK] Pre-commit hook starting..." >&2\necho "[HOOK] PWD: $PWD" >&2\necho "[HOOK] GIT_DIR: $GIT_DIR" >&2\n\n# Try to find git root: GIT_DIR env var (set by git), or search manually\nGIT_ROOT=""\n\nif [ -n "$GIT_DIR" ] && [ -d "$GIT_DIR" ]; then\n  # GIT_DIR is absolute or relative, try to resolve it\n  if [ -d "$GIT_DIR/.." ]; then\n    # GIT_DIR is typically .git, so parent is the root\n    GIT_ROOT=$(cd "$GIT_DIR/.." && pwd)\n    echo "[HOOK] Found git root via GIT_DIR: $GIT_ROOT" >&2\n  fi\nfi\n\n# Fallback: try git command\nif [ -z "$GIT_ROOT" ]; then\n  GIT_ROOT=$(git rev-parse --show-toplevel 2>/dev/null)\n  if [ $? -eq 0 ] && [ -n "$GIT_ROOT" ]; then\n    echo "[HOOK] Found git root via git command: $GIT_ROOT" >&2\n  else\n    GIT_ROOT=""\n  fi\nfi\n\n# Last resort: search manually from current directory\nif [ -z "$GIT_ROOT" ]; then\n  echo "[HOOK] Searching for .git directory..." >&2\n  CURRENT_DIR="$PWD"\n  for i in 1 2 3 4 5 6 7 8 9 10; do\n    if [ -d "$CURRENT_DIR/.git" ]; then\n      GIT_ROOT="$CURRENT_DIR"\n      echo "[HOOK] Found .git at: $GIT_ROOT" >&2\n      break\n    fi\n    PARENT=$(dirname "$CURRENT_DIR")\n    if [ "$PARENT" = "$CURRENT_DIR" ]; then\n      break\n    fi\n    CURRENT_DIR="$PARENT"\n  done\nfi\n\nif [ -z "$GIT_ROOT" ] || [ ! -d "$GIT_ROOT/.git" ]; then\n  echo "[HOOK] Error: Could not find git repository (.git directory)" >&2\n  exit 0\nfi\n\necho "[HOOK] Git root: $GIT_ROOT" >&2\n\n# Change to git root\ncd "$GIT_ROOT" || exit 0\n\nMARKER_FILE="$GIT_ROOT/.vscode/${MARKER_NAME}"\necho "[HOOK] Looking for marker at: $MARKER_FILE" >&2\nif [ ! -f "$MARKER_FILE" ]; then\n  echo "[HOOK] Pre-commit disabled (no marker file)" >&2\n  exit 0\nfi\n\nSTAGED_FILES=$(git diff --cached --name-only --diff-filter=ACMRT)\nif [ -z "$STAGED_FILES" ]; then\n  echo "[HOOK] No staged files to review" >&2\n  exit 0\nfi\n\necho "[HOOK] Staged files: $STAGED_FILES" >&2\n\n# Find a Python interpreter cross-platform (Windows/git-bash & *nix)\nPY_CMD=\nif command -v py >/dev/null 2>&1; then\n  PY_CMD=py\n  echo "[HOOK] Using py interpreter" >&2\nelif command -v python3 >/dev/null 2>&1; then\n  PY_CMD=python3\n  echo "[HOOK] Using python3 interpreter" >&2\nelif command -v python >/dev/null 2>&1; then\n  PY_CMD=python\n  echo "[HOOK] Using python interpreter" >&2\nelse\n  echo "[HOOK] Python interpreter not found (tried: py, python3, python)." >&2\n  exit 0\nfi\n\necho "[HOOK] Running: $PY_CMD $GIT_ROOT/backend/llm-review.py $STAGED_FILES" >&2\nexport CAT_GIT_ROOT="$GIT_ROOT"\n"$PY_CMD" "$GIT_ROOT/backend/llm-review.py" $STAGED_FILES\nSTATUS=$?\necho "[HOOK] Python script exited with status: $STATUS" >&2\nif [ $STATUS -ne 0 ]; then\n  echo "Pre-commit LLM review failed."\n  exit $STATUS\nfi\nexit 0\n`;
}

async function fileExists(p: string): Promise<boolean> {
  try {
    await fs.promises.access(p, fs.constants.F_OK);
    return true;
  } catch {
    return false;
  }
}