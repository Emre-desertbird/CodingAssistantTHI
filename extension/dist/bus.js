"use strict";
var __createBinding = (this && this.__createBinding) || (Object.create ? (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    var desc = Object.getOwnPropertyDescriptor(m, k);
    if (!desc || ("get" in desc ? !m.__esModule : desc.writable || desc.configurable)) {
      desc = { enumerable: true, get: function() { return m[k]; } };
    }
    Object.defineProperty(o, k2, desc);
}) : (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    o[k2] = m[k];
}));
var __setModuleDefault = (this && this.__setModuleDefault) || (Object.create ? (function(o, v) {
    Object.defineProperty(o, "default", { enumerable: true, value: v });
}) : function(o, v) {
    o["default"] = v;
});
var __importStar = (this && this.__importStar) || (function () {
    var ownKeys = function(o) {
        ownKeys = Object.getOwnPropertyNames || function (o) {
            var ar = [];
            for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) ar[ar.length] = k;
            return ar;
        };
        return ownKeys(o);
    };
    return function (mod) {
        if (mod && mod.__esModule) return mod;
        var result = {};
        if (mod != null) for (var k = ownKeys(mod), i = 0; i < k.length; i++) if (k[i] !== "default") __createBinding(result, mod, k[i]);
        __setModuleDefault(result, mod);
        return result;
    };
})();
Object.defineProperty(exports, "__esModule", { value: true });
exports.wireWebviewMessaging = wireWebviewMessaging;
exports.togglePreCommitHook = togglePreCommitHook;
exports.disablePrecommitOnDeactivate = disablePrecommitOnDeactivate;
const vscode = __importStar(require("vscode"));
const cp = __importStar(require("child_process"));
const path = __importStar(require("path"));
const fs = __importStar(require("fs"));
function wireWebviewMessaging(webview, ctx) {
    const onMsg = webview.onDidReceiveMessage(async (msg) => {
        switch (msg.type) {
            case 'run':
                vscode.window.showInformationMessage('Run triggered');
                webview.postMessage({ type: 'status', message: 'Running…' });
                break;
            case 'test':
                vscode.window.showInformationMessage('Test triggered');
                webview.postMessage({ type: 'status', message: 'Testing…' });
                break;
            case 'applyAll':
                await applyAllSampleEdit();
                webview.postMessage({ type: 'status', message: 'Applied all.' });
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
                console.log(`[PreCommit] Toggle received: ${msg.enabled}`);
                await togglePreCommitHook(msg.enabled, ctx);
                console.log(`[PreCommit] Toggle completed: ${msg.enabled}`);
                webview.postMessage({ type: 'status', message: `Pre-commit ${msg.enabled ? 'enabled' : 'disabled'}` });
                break;
        }
    }, undefined, ctx.subscriptions);
    return onMsg;
}
// Demo that "Apply All" could aggregate edits from your model:
async function applyAllSampleEdit() {
    const editor = vscode.window.activeTextEditor;
    if (!editor)
        return;
    const edit = new vscode.WorkspaceEdit();
    const uri = editor.document.uri;
    edit.insert(uri, new vscode.Position(0, 0), '// [Assistant] Applied a fix\n');
    await vscode.workspace.applyEdit(edit);
    await editor.document.save();
}
const HOOK_HEADER = '# thiCodingAssistant managed pre-commit hook';
const MARKER_NAME = '.llm-precommit-enabled';
// Toggle pre-commit hook on/off (managed per-workspace)
async function togglePreCommitHook(enabled, ctx) {
    const rootPath = getWorkspaceRoot();
    if (!rootPath)
        return;
    const hookPath = path.join(rootPath, '.git', 'hooks', 'pre-commit');
    const markerPath = path.join(rootPath, '.vscode', MARKER_NAME);
    try {
        if (enabled) {
            await enableManagedHook({ rootPath, hookPath, markerPath });
            vscode.window.showInformationMessage('Pre-commit hook enabled for this workspace');
        }
        else {
            await disableManagedHook({ hookPath, markerPath });
            vscode.window.showInformationMessage('Pre-commit hook disabled for this workspace');
        }
        await ctx.workspaceState.update('precommit.enabled', enabled);
    }
    catch (error) {
        vscode.window.showErrorMessage(`Failed to toggle pre-commit: ${error}`);
    }
}
async function disablePrecommitOnDeactivate(ctx) {
    const enabled = ctx.workspaceState.get('precommit.enabled');
    if (!enabled)
        return;
    const rootPath = getWorkspaceRoot();
    if (!rootPath)
        return;
    const hookPath = path.join(rootPath, '.git', 'hooks', 'pre-commit');
    const markerPath = path.join(rootPath, '.vscode', MARKER_NAME);
    await disableManagedHook({ hookPath, markerPath });
    await ctx.workspaceState.update('precommit.enabled', false);
}
function getWorkspaceRoot() {
    const workspaceFolders = vscode.workspace.workspaceFolders;
    if (!workspaceFolders || workspaceFolders.length === 0) {
        vscode.window.showErrorMessage('No workspace folder found');
        return undefined;
    }
    return workspaceFolders[0].uri.fsPath;
}
async function enableManagedHook(opts) {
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
async function disableManagedHook(opts) {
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
function buildHookScript() {
    // POSIX shell hook; Git for Windows ships with sh, so this works cross-platform.
    return `#!/bin/sh\n${HOOK_HEADER}\n\nMARKER_FILE=".vscode/${MARKER_NAME}"\nif [ ! -f "$MARKER_FILE" ]; then\n  exit 0\nfi\n\nSTAGED_FILES=$(git diff --cached --name-only --diff-filter=ACMRT)\nif [ -z "$STAGED_FILES" ]; then\n  exit 0\nfi\n\npy backend/llm-review.py $STAGED_FILES\nSTATUS=$?\nif [ $STATUS -ne 0 ]; then\n  echo "Pre-commit LLM review failed."\n  exit $STATUS\nfi\nexit 0\n`;
}
async function fileExists(p) {
    try {
        await fs.promises.access(p, fs.constants.F_OK);
        return true;
    }
    catch {
        return false;
    }
}
function execCommand(command, cwd) {
    return new Promise((resolve, reject) => {
        cp.exec(command, { cwd }, (error, stdout, stderr) => {
            if (error) {
                reject(stderr || error.message);
            }
            else {
                resolve(stdout);
            }
        });
    });
}
//# sourceMappingURL=bus.js.map