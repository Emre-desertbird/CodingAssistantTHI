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
const path = __importStar(require("path"));
const fs = __importStar(require("fs"));
const cp = __importStar(require("child_process"));
const config_1 = require("./config");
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
                    webview.postMessage({ type: 'status', message: `Pre-commit ${msg.enabled ? 'enabled' : 'disabled'}` });
                }
                catch (e) {
                    vscode.window.showWarningMessage('Coding Assistant: backend error; extension may be degraded');
                    webview.postMessage({ type: 'status', message: 'Backend error; extension degraded' });
                }
                break;
        }
    }, undefined, ctx.subscriptions);
    return onMsg;
}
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
async function togglePreCommitHook(enabled, ctx, extensionPath) {
    const workspaceRoot = getWorkspaceRoot();
    if (!workspaceRoot)
        return;
    const gitRoot = await findGitRoot(workspaceRoot);
    if (!gitRoot) {
        const choice = await vscode.window.showErrorMessage('Could not find git repository. Is the workspace folder inside a git repository?', 'Open Folder', 'Cancel');
        if (choice === 'Open Folder')
            vscode.commands.executeCommand('vscode.openFolder');
        return;
    }
    const hookPath = path.join(gitRoot, '.git', 'hooks', 'pre-commit');
    try {
        if (enabled) {
            await enableManagedHook({ rootPath: gitRoot, hookPath });
            try {
                await runGitCommand(gitRoot, ['config', 'cat.precommit-enabled', 'true']);
            }
            catch (e) {
                const configPath = path.join(gitRoot, '.git', 'config');
                try {
                    let content = await fs.promises.readFile(configPath, 'utf8');
                    if (!content.includes('[cat]'))
                        content += '\n[cat]\n\tprecommit-enabled = true\n';
                    else if (!content.includes('cat.precommit-enabled'))
                        content += '\tprecommit-enabled = true\n';
                    else
                        content = content.replace(/cat\.precommit-enabled = .*/, 'cat.precommit-enabled = true');
                    await fs.promises.writeFile(configPath, content, 'utf8');
                }
                catch { }
            }
            vscode.window.showInformationMessage('Pre-commit hook enabled for this workspace');
        }
        else {
            await disableManagedHook({ hookPath });
            try {
                await runGitCommand(gitRoot, ['config', 'cat.precommit-enabled', 'false']);
            }
            catch (e) {
                const configPath = path.join(gitRoot, '.git', 'config');
                try {
                    let content = await fs.promises.readFile(configPath, 'utf8');
                    if (!content.includes('[cat]'))
                        content += '\n[cat]\n\tprecommit-enabled = false\n';
                    else if (!content.includes('cat.precommit-enabled'))
                        content += '\tprecommit-enabled = false\n';
                    else
                        content = content.replace(/cat\.precommit-enabled = .*/, 'cat.precommit-enabled = false');
                    await fs.promises.writeFile(configPath, content, 'utf8');
                }
                catch { }
            }
            vscode.window.showInformationMessage('Pre-commit hook disabled for this workspace');
        }
        await ctx.workspaceState.update('precommit.enabled', enabled);
    }
    catch (err) {
        vscode.window.showErrorMessage(`Failed to toggle pre-commit: ${err}`);
    }
}
async function disablePrecommitOnDeactivate(ctx) {
    const workspaceRoot = getWorkspaceRoot();
    if (!workspaceRoot)
        return;
    const gitRoot = await findGitRoot(workspaceRoot);
    if (!gitRoot)
        return;
    const hookPath = path.join(gitRoot, '.git', 'hooks', 'pre-commit');
    await disableManagedHook({ hookPath });
    // Do not change user's saved preference in workspaceState or repo config here.
    // We only remove the hook temporarily; activation restores based on last choice.
}
function getWorkspaceRoot() {
    const wf = vscode.workspace.workspaceFolders;
    if (!wf || wf.length === 0) {
        vscode.window.showErrorMessage('No workspace folder found');
        return undefined;
    }
    return wf[0].uri.fsPath;
}
async function findGitRoot(startPath) {
    return new Promise((resolve) => {
        const proc = cp.spawn('git', ['rev-parse', '--show-toplevel'], { cwd: startPath, stdio: ['ignore', 'pipe', 'pipe'] });
        let stdout = '';
        proc.stdout?.on('data', (d) => { stdout += d.toString(); });
        proc.on('close', (code) => {
            if (code === 0 && stdout.trim())
                resolve(stdout.trim());
            else
                findGitRootManual(startPath).then(resolve);
        });
        proc.on('error', () => findGitRootManual(startPath).then(resolve));
    });
}
async function findGitRootManual(startPath) {
    let currentPath = startPath;
    for (let i = 0; i < 10; i++) {
        const gitPath = path.join(currentPath, '.git');
        try {
            const stat = await fs.promises.stat(gitPath);
            if (stat.isDirectory() || stat.isFile())
                return currentPath;
        }
        catch { }
        const parent = path.dirname(currentPath);
        if (parent === currentPath)
            break;
        currentPath = parent;
    }
    return undefined;
}
async function runGitCommand(rootPath, args) {
    return new Promise((resolve, reject) => {
        const proc = cp.spawn('git', args, { cwd: rootPath });
        let stderr = '';
        proc.stderr?.on('data', (d) => { stderr += d.toString(); });
        proc.on('close', (code) => {
            if (code === 0)
                resolve();
            else
                reject(new Error(`git ${args[0]} failed: ${stderr.trim() || `code ${code}`}`));
        });
        proc.on('error', (err) => reject(new Error(`Failed to run git: ${err.message}`)));
    });
}
async function enableManagedHook(opts) {
    const { hookPath, rootPath } = opts;
    await fs.promises.mkdir(path.dirname(hookPath), { recursive: true });
    if (await fileExists(hookPath)) {
        const existing = await fs.promises.readFile(hookPath, 'utf8');
        if (!existing.includes(HOOK_HEADER))
            throw new Error('A pre-commit hook already exists and is not managed by thiCodingAssistant.');
    }
    const hookScript = await getHookScriptFromBackend(rootPath);
    await fs.promises.writeFile(hookPath, hookScript, { encoding: 'utf8' });
    await fs.promises.chmod(hookPath, 0o755);
}
async function disableManagedHook(opts) {
    const { hookPath } = opts;
    if (await fileExists(hookPath)) {
        const existing = await fs.promises.readFile(hookPath, 'utf8');
        if (existing.includes(HOOK_HEADER))
            await fs.promises.unlink(hookPath);
    }
}
async function getHookScriptFromBackend(rootPath) {
    const serverUrl = `${config_1.SERVER_BACKEND}/get-hook-script`;
    const localUrl = `${config_1.LOCAL_BACKEND}/get-hook-script`;
    const defaultMinimal = `#!/bin/sh\n${HOOK_HEADER}\n\n# Minimal fallback: respect repo config and allow commits when backend unreachable\nGIT_ROOT=$(git rev-parse --show-toplevel 2>/dev/null)\n[ -z \"$GIT_ROOT\" ] && exit 0\nHOOK_ENABLED=$(git config --file \"$GIT_ROOT/.git/config\" --get cat.precommit-enabled 2>/dev/null)\n[ \"$HOOK_ENABLED\" != \"true\" ] && exit 0\necho \"[HOOK] Backend-provided script unavailable; allowing commit\" >&2\nexit 0\n`;
    try {
        const resp = await fetch(serverUrl);
        if (resp.ok)
            return await resp.text();
    }
    catch { }
    try {
        const resp2 = await fetch(localUrl);
        if (resp2.ok)
            return await resp2.text();
    }
    catch { }
    return defaultMinimal;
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
//# sourceMappingURL=bus.js.map