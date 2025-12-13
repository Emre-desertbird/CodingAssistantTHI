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
                await togglePreCommitHook(msg.enabled, ctx);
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
// Toggle pre-commit hook on/off
async function togglePreCommitHook(enabled, ctx) {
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
        }
        else {
            // Disable pre-commit hook by setting hooks path to /dev/null
            await execCommand('git config --local core.hooksPath /dev/null', rootPath);
            vscode.window.showInformationMessage('Pre-commit hook disabled');
        }
        // Store the state in workspace settings
        ctx.workspaceState.update('precommit.enabled', enabled);
    }
    catch (error) {
        vscode.window.showErrorMessage(`Failed to toggle pre-commit: ${error}`);
    }
}
// Ensure pre-commit is disabled on extension deactivate (optional cleanup)
async function disablePrecommitOnDeactivate(ctx) {
    const workspaceFolders = vscode.workspace.workspaceFolders;
    if (!workspaceFolders || workspaceFolders.length === 0)
        return;
    const rootPath = workspaceFolders[0].uri.fsPath;
    try {
        await execCommand('git config --local core.hooksPath /dev/null', rootPath);
        await ctx.workspaceState.update('precommit.enabled', false);
    }
    catch {
        // Best-effort cleanup; ignore errors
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