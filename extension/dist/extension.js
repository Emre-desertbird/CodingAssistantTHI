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
exports.activate = activate;
exports.deactivate = deactivate;
exports.setAssistantWebviewRef = setAssistantWebviewRef;
const vscode = __importStar(require("vscode"));
const view_1 = require("./view");
const bus_1 = require("./bus");
async function activate(context) {
    // Register the side view provider
    context.subscriptions.push(vscode.window.registerWebviewViewProvider('codingAssistant.view', new view_1.AssistantViewProvider(context)));
    // Register a second sidebar view for chat-only UI (separate, draggable/minimizable)
    // Toolbar commands
    context.subscriptions.push(vscode.commands.registerCommand('codingassistant.run', () => {
        vscode.window.showInformationMessage('Run requested…');
        postToAssistant({ type: 'status', message: 'Running…' });
    }), vscode.commands.registerCommand('codingassistant.test', () => {
        vscode.window.showInformationMessage('Test requested…');
        postToAssistant({ type: 'status', message: 'Testing…' });
    }), vscode.commands.registerCommand('codingassistant.chat', async () => {
        const text = await vscode.window.showInputBox({ prompt: 'Message to AI' });
        if (text)
            postToAssistant({ type: 'chat', text });
    }), vscode.commands.registerCommand('codingassistant.applyAll', async () => {
        await vscode.commands.executeCommand('workbench.action.files.save');
        postToAssistant({ type: 'applyAll' });
    }));
    // Enable pre-commit hook by default on first activation
    const hasBeenActivated = context.workspaceState.get('extension.hasBeenActivated');
    if (!hasBeenActivated) {
        await (0, bus_1.togglePreCommitHook)(true, context);
        await context.workspaceState.update('extension.hasBeenActivated', true);
    }
    // Reveal the container so you see the view immediately
    vscode.commands.executeCommand('workbench.view.extension.thi-coding-assistant');
    // Keep the ref to webview in this module so commands can talk to it
    context.subscriptions.push({ dispose: () => (0, view_1.setAssistantWebview)(undefined) });
}
function deactivate(context) {
    // Ensure managed pre-commit hook is cleaned up when the extension unloads
    void (0, bus_1.disablePrecommitOnDeactivate)(context);
    (0, view_1.resetSessionHistory)();
}
let lastAssistantWebview;
function setAssistantWebviewRef(wv) {
    lastAssistantWebview = wv;
}
function postToAssistant(message) {
    lastAssistantWebview?.postMessage(message);
}
//# sourceMappingURL=extension.js.map