import * as vscode from 'vscode';
import { setAssistantWebviewRef } from './extension';
import { wireWebviewMessaging } from './bus';
import * as cp from 'child_process';
import * as fs from 'fs';
import * as path from 'path';
import { SERVER_BACKEND, LOCAL_BACKEND } from './config';

type ChatMessage = {
  id: string;
  role: 'user' | 'assistant' | 'system';
  text: string;
  ts: number;
  mode?: string;
  suggestionId?: string;
  triggeredByMessageId?: string;
};

// Session-scoped history: kept in-memory per VS Code session.
// visibleHistory drives what the webview shows when it reloads.
// contextHistory is what we send to the backend for conversation continuity.
const visibleHistory: ChatMessage[] = [];
const contextHistory: ChatMessage[] = [];
const sentPayloadByUserId = new Map<
  string,
  {
    payload: any;
    mode: string;
    model: string;
    isSuggestionMode: boolean;
    isSummaryMode: boolean;
    selectionRange?: vscode.Range;
    documentUri?: string;
  }
>();

// Deduplicate pre-commit status forwards when fs.watch fires multiple events
let lastPrecommitStatusRaw = '';

const HISTORY_LIMIT = 50;
const CONTEXT_LIMIT = 100;

const recordVisible = (msg: ChatMessage) => {
  if (msg.triggeredByMessageId) {
    const idx = visibleHistory.findIndex(
      (m) => m.role === 'assistant' && m.triggeredByMessageId === msg.triggeredByMessageId
    );
    if (idx !== -1) visibleHistory.splice(idx, 1);
  }
  visibleHistory.push(msg);
  if (visibleHistory.length > HISTORY_LIMIT) {
    visibleHistory.splice(0, visibleHistory.length - HISTORY_LIMIT);
  }
};

const recordContext = (msg: ChatMessage) => {
  if (msg.triggeredByMessageId) {
    const idx = contextHistory.findIndex(
      (m) => m.role === 'assistant' && m.triggeredByMessageId === msg.triggeredByMessageId
    );
    if (idx !== -1) contextHistory.splice(idx, 1);
  }
  contextHistory.push(msg);
  if (contextHistory.length > CONTEXT_LIMIT) {
    contextHistory.splice(0, contextHistory.length - CONTEXT_LIMIT);
  }
};

// (Removed old pre-commit result file watcher artifacts)

export class AssistantViewProvider implements vscode.WebviewViewProvider {
  constructor(private readonly ctx: vscode.ExtensionContext) {}

  async resolveWebviewView(view: vscode.WebviewView) {
    const { webview } = view;
    const activationTime = Date.now();

    webview.options = {
      enableScripts: true,
      localResourceRoots: [vscode.Uri.joinPath(this.ctx.extensionUri, 'media')]
    };

    const script = webview.asWebviewUri(
      vscode.Uri.joinPath(this.ctx.extensionUri, 'media', 'assets', 'rightview.js')
    );
    const style = webview.asWebviewUri(
      vscode.Uri.joinPath(this.ctx.extensionUri, 'media', 'assets', 'styles.css')
    );

    const csp = [
      `default-src 'none'`,
      `img-src ${webview.cspSource} https: data:`,
      `style-src ${webview.cspSource}`,
      `script-src 'nonce-xyz'`,
      `font-src ${webview.cspSource}`
    ].join('; ');

    webview.html = `
      <!DOCTYPE html>
      <html>
      <head>
        <meta charset="utf-8" />
        <meta http-equiv="Content-Security-Policy" content="${csp}" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <link rel="stylesheet" href="${style}">
      </head>
      <body>
        <div id="app"></div>
        <script nonce="xyz">window.__vscode__ = acquireVsCodeApi();</script>
        <script nonce="xyz" type="module" src="${script}"></script>
      </body>
      </html>
    `;

    // Expose this webview so commands can post messages to it
    setAssistantWebviewRef(webview);

    // Try server backend first, then fall back to local
    let resolvedBackendUrl: string | null = null;
    let backendStatus: 'server' | 'local' | 'offline' = 'offline';

    const getBackendBaseUrl = async (): Promise<string> => {
      // If already resolved, return cached value
      if (resolvedBackendUrl) return resolvedBackendUrl;

      // Try server backend first with a short timeout
      try {
        const serverTimeoutPromise = new Promise((_, reject) =>
          setTimeout(() => reject(new Error('Timeout')), 5000)
        );
        await Promise.race([
          fetch(`${SERVER_BACKEND}/health`, { method: 'GET' }),
          serverTimeoutPromise
        ]);
        resolvedBackendUrl = SERVER_BACKEND;
        backendStatus = 'server';
        return SERVER_BACKEND;
      } catch (e) {
        // Server unavailable or timed out. Try local-backend if it is running.
        try {
          const localTimeoutPromise = new Promise((_, reject) =>
            setTimeout(() => reject(new Error('Timeout')), 5000)
          );
          await Promise.race([
            fetch(`${LOCAL_BACKEND}/health`, { method: 'GET' }),
            localTimeoutPromise
          ]);
          resolvedBackendUrl = LOCAL_BACKEND;
          backendStatus = 'local';
          return LOCAL_BACKEND;
        } catch (e2) {
          resolvedBackendUrl = SERVER_BACKEND;
          backendStatus = 'offline';
          return SERVER_BACKEND;
        }
      }
    };

    const suggestionStore = new Map<
      string,
      {
        documentUri: string;
        lineNumber: number;
        replacement: string;
        originalCode?: string;
        selectionRange?: {
          start: { line: number; character: number };
          end: { line: number; character: number };
        };
      }
    >();

    // Helper function to strip markdown code blocks
    const stripMarkdownCodeBlocks = (text: string): string => {
      // Remove markdown code blocks (```language ... ```)
      return text
        .replace(/^```[\s\S]*?\n/m, '') // Remove opening fence with optional language
        .replace(/\n```$/m, '') // Remove closing fence
        .trim();
    };

    // Wire centralized messaging (handles pre-commit toggle, etc.)
    wireWebviewMessaging(webview, this.ctx);

    // Inform webview of current pre-commit toggle state (default true)
    const savedPrecommit = this.ctx.workspaceState.get<boolean>('precommit.enabled');
    const precommitEnabled = savedPrecommit === undefined ? true : savedPrecommit;
    webview.postMessage({ type: 'precommit-status', enabled: precommitEnabled });
    // Watch .git/thi-cat/precommit.json to forward simple system messages
    try {
      const baseFolder = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath || '';
      const gitRoot = await findGitRoot(baseFolder);
      if (gitRoot) {
        const statusDir = path.join(gitRoot, '.git', 'thi-cat');
        const statusFile = path.join(statusDir, 'precommit.json');
        // If a very recent 'started' event exists, show it
        if (fs.existsSync(statusDir)) {
          try {
            const stat = fs.statSync(statusFile);
            if (stat.isFile() && stat.mtimeMs >= activationTime - 10000) {
              const raw = fs.readFileSync(statusFile, 'utf8');
              const json = JSON.parse(raw);
              if (json && json.event === 'started') {
                forwardPrecommitStatusIfExists(statusFile, webview);
              }
            }
          } catch {}
          const watcher = fs.watch(statusDir, { persistent: false }, (event, filename) => {
            if (!filename) return;
            if (filename.toString().toLowerCase() !== 'precommit.json') return;
            setTimeout(() => forwardPrecommitStatusIfExists(statusFile, webview), 50);
          });
          this.ctx.subscriptions.push({ dispose: () => watcher.close() });
        }
      }
    } catch {}

    webview.onDidReceiveMessage(async (msg) => {
            // Handle selection check from webview for suggestion/summary modes
            if (msg.type === 'check-selection') {
              const mode = msg.mode;
              let hasSelection = false;
              const editor = vscode.window.activeTextEditor;
              if (editor) {
                const sel = editor.selection;
                hasSelection = !sel.isEmpty && editor.document.getText(sel).trim().length > 0;
              }
              webview.postMessage({
                type: 'selection-check-result',
                hasSelection,
                mode,
              });
              return;
            }
      if (!msg || !msg.type) return;

      // Handle thinking cancellation - remove from history
      if (msg.type === 'cancel-thinking') {
        const { userMessageId } = msg;
        if (userMessageId) {
          // Remove the user message and any associated assistant response from history
          const userIdx = visibleHistory.findIndex((m) => m.id === userMessageId);
          if (userIdx !== -1) {
            visibleHistory.splice(userIdx, 1);
          }
          const assistantIdx = visibleHistory.findIndex(
            (m) => m.role === 'assistant' && m.triggeredByMessageId === userMessageId
          );
          if (assistantIdx !== -1) {
            visibleHistory.splice(assistantIdx, 1);
          }
          
          // Also remove from context history
          const ctxUserIdx = contextHistory.findIndex((m) => m.id === userMessageId);
          if (ctxUserIdx !== -1) {
            contextHistory.splice(ctxUserIdx, 1);
          }
          const ctxAssistantIdx = contextHistory.findIndex(
            (m) => m.role === 'assistant' && m.triggeredByMessageId === userMessageId
          );
          if (ctxAssistantIdx !== -1) {
            contextHistory.splice(ctxAssistantIdx, 1);
          }
        }
        return;
      }

      // 0) Load chat history from backend
      if (msg.type === 'load-history-request') {
        const history = visibleHistory.slice(-HISTORY_LIMIT);
        webview.postMessage({
          type: 'load-history-response',
          history,
        });
        return;
      }

      // 0.4) Manual code review of entire current file
      if (msg.type === 'manual-review-request') {
        const editor = vscode.window.activeTextEditor;
        if (!editor) {
          webview.postMessage({
            type: 'manual-review-response',
            message: {
              id: `s-${Date.now()}`,
              role: 'system',
              text: '⚠️ No active editor. Please open a file to review.',
              ts: Date.now()
            }
          });
          return;
        }

        const code = editor.document.getText();
        const fileName = editor.document.fileName;
        const documentUri = editor.document.uri.toString();
        
        if (!code.trim()) {
          webview.postMessage({
            type: 'manual-review-response',
            message: {
              id: `s-${Date.now()}`,
              role: 'system',
              text: '⚠️ File is empty.',
              ts: Date.now()
            }
          });
          return;
        }

        const baseUrl = await getBackendBaseUrl();
        const url = `${baseUrl}/review-selection`;

        try {
          const res = await fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              code: code,
              path: fileName
            })
          });

          const data: any = await res.json().catch(() => ({}));
          
          if (data.status === 'OK') {
            webview.postMessage({
              type: 'manual-review-response',
              message: {
                id: `a-${Date.now()}`,
                role: 'assistant',
                text: '✅ **Perfect!** No critical issues found. Your code looks great!',
                ts: Date.now()
              }
            });
          } else if (data.status === 'NEEDS_FIXES' && data.fixes) {
            // Create stable fix IDs based on documentUri + line number
            const fixesWithIds = data.fixes.map((fix: any) => {
              const stableFixId = `fix-${documentUri}-line-${fix.line}`;
              
              // Store fix with stable ID
              suggestionStore.set(stableFixId, {
                documentUri,
                lineNumber: fix.line - 1, // Convert to 0-indexed
                replacement: fix.fix,
                originalCode: undefined
              });

              return {
                id: stableFixId,
                line: fix.line,
                type: fix.type,
                why: fix.why,
                fix: fix.fix
              };
            });

            // Send fixes to UI with proper formatting
            const source = data.source || 'unknown';
            const model = data.model || '';
            const sourceInfo = source !== 'unknown' ? `_Reviewed by ${model} (${source})_` : '';

            webview.postMessage({
              type: 'manual-review-response',
              fixes: fixesWithIds,
              sourceInfo: sourceInfo,
              fixCount: fixesWithIds.length
            });
          } else if (data.error) {
            webview.postMessage({
              type: 'manual-review-response',
              message: {
                id: `s-${Date.now()}`,
                role: 'system',
                text: `❌ Review failed: ${data.error}`,
                ts: Date.now()
              }
            });
          } else {
            webview.postMessage({
              type: 'manual-review-response',
              message: {
                id: `s-${Date.now()}`,
                role: 'system',
                text: '❓ Unexpected response from backend',
                ts: Date.now()
              }
            });
          }
        } catch (e: any) {
          webview.postMessage({
            type: 'manual-review-response',
            message: {
              id: `s-${Date.now()}`,
              role: 'system',
              text: `❌ Review request failed: ${e?.message || String(e)}`,
              ts: Date.now()
            }
          });
        }
        return;
      }

      // 0.5) Clear chat history
      if (msg.type === 'clear-history-request') {
        const choice = await vscode.window.showInformationMessage(
          'Clear chat history?',
          { modal: true },
          'Clear view only',
          'Clear view and context'
        );

        if (!choice) {
          webview.postMessage({ type: 'clear-history-response', ok: false, clearedContext: false });
          return;
        }

        const clearContext = choice === 'Clear view and context';

        visibleHistory.length = 0;
        if (clearContext) {
          contextHistory.length = 0;
        }

        webview.postMessage({ type: 'clear-history-response', ok: true, clearedContext: clearContext });
        return;
      }

      // 0.75) Fetch available models (with timeout fallback)
      if (msg.type === 'fetch-models') {
        const timeoutPromise = new Promise((_, reject) =>
          setTimeout(() => reject(new Error('Timeout')), 2000)
        );

        try {
          const baseUrl = await getBackendBaseUrl();
          const url = `${baseUrl}/models`;
          const fetchPromise = fetch(url, { method: 'GET' });
          const res = await Promise.race([fetchPromise, timeoutPromise]);
          const data: any = await (res as Response).json().catch(() => ({}));

          webview.postMessage({
            type: 'models-loaded',
            models: data.models || [],
            source: data.source || 'unknown',
            default: data.default || '',
            warning: data.warning || (backendStatus === 'local' ? '(Using local backend - developer mode)' : '')
          });
        } catch (e) {
          // Re-check current backend status to provide accurate error message
          // (status may have changed since initial resolution)
          let currentStatus: 'server' | 'local' | 'offline' = backendStatus;

          try {
            const serverTimeoutPromise = new Promise((_, reject) =>
              setTimeout(() => reject(new Error('Timeout')), 800)
            );
            await Promise.race([
              fetch(`${SERVER_BACKEND}/health`, { method: 'GET' }),
              serverTimeoutPromise
            ]);
            currentStatus = 'server';
          } catch {
            try {
              const localTimeoutPromise = new Promise((_, reject) =>
                setTimeout(() => reject(new Error('Timeout')), 800)
              );
              await Promise.race([
                fetch(`${LOCAL_BACKEND}/health`, { method: 'GET' }),
                localTimeoutPromise
              ]);
              currentStatus = 'local';
            } catch {
              currentStatus = 'offline';
            }
          }

          if (currentStatus === 'offline') {
            // Both backends failed - show user-friendly error
            const errorRaw = (e as Error)?.message || 'Connection failed';
            const timestamp = new Date().toISOString();
            
            // Explain error type more clearly
            let errorExplanation: string;
            if (errorRaw === 'Timeout') {
              errorExplanation = 'Request timed out - backend did not respond within 3 seconds';
            } else if (errorRaw.includes('fetch') || errorRaw.includes('Failed')) {
              errorExplanation = 'Network connection failed - unable to reach backend server';
            } else {
              errorExplanation = errorRaw;
            }
            
            const warningMessage = 
              `❌ CAT Backend Unavailable\n\n` +
              `Connection Error: ${errorExplanation}\n` +
              `Timestamp: ${timestamp}\n\n` +
              `Please try:\n` +
              `  1. Connect to THI VPN if not already connected\n` +
              `  2. Click the refresh button to retry\n` +
              `  3. Check your internet connection\n\n` +
              `Developers: Run 'py app.py' in backend/ directory\n\n` +
              `If the problem persists, contact:\n` +
              `Raviteja.Boddu@thi.de with this error message.`;

            webview.postMessage({
              type: 'models-loaded',
              models: [],
              source: 'error',
              default: '',
              warning: warningMessage
            });
          } else {
            // Only server failed, local is working - fallback to Qwen via Groq
            webview.postMessage({
              type: 'models-loaded',
              models: [{ name: 'qwen/qwen3-32b', parameter_size: 'via Groq' }],
              source: 'groq',
              default: 'qwen/qwen3-32b',
              warning: 'Server backend unavailable. Using Qwen via Groq API (Ollama only available on Kubernetes cluster). Click refresh to retry.'
            });
          }
        }
        return;
      }

      // 1) Mode changes from UI
      if (msg.type === 'mode-action') {
        const newMode = msg.mode as string;
        const action = msg.action as string;

        // Mode handled inline; no external handler needed

        console.log(`[Mode Action] action=${action}, mode=${newMode}`);
        vscode.window.showInformationMessage(`Switched to ${newMode} mode`);

        webview.postMessage({
          type: 'mode-result',
          ok: true,
          action,
          mode: newMode,
          result: { message: `Mode switched to ${newMode}` },
        });

        return;
      }

      // 2) Apply suggestion: patch current file
      if (msg.type === 'suggestion-apply') {
        const suggestionId = msg.suggestionId as string | undefined;
        if (!suggestionId) return;

        const record = suggestionStore.get(suggestionId);
        if (!record) {
          vscode.window.showErrorMessage('Suggestion not found (maybe view was reloaded).');
          return;
        }

        const editor =
          vscode.window.visibleTextEditors.find(
            (ed) => ed.document.uri.toString() === record.documentUri
          ) ?? vscode.window.activeTextEditor;

        if (!editor || editor.document.uri.toString() !== record.documentUri) {
          vscode.window.showErrorMessage('Cannot apply suggestion: original file is not open.');
          return;
        }

        // Use full selection range if available, otherwise fall back to single line
        const replaceRange = record.selectionRange
          ? new vscode.Range(
              new vscode.Position(record.selectionRange.start.line, record.selectionRange.start.character),
              new vscode.Position(record.selectionRange.end.line, record.selectionRange.end.character)
            )
          : editor.document.lineAt(record.lineNumber).range;

        await editor.edit((editBuilder) => {
          editBuilder.replace(replaceRange, record.replacement);
        });

        vscode.window.showInformationMessage('Fix applied successfully.');
        return;
      }

      if (msg.type === 'regenerate-request') {
        const userId = msg.userMessageId as string | undefined;
        if (!userId || !sentPayloadByUserId.has(userId)) {
          webview.postMessage({
            type: 'chat-receive',
            message: {
              id: `s-${Date.now()}`,
              role: 'system',
              text: 'Cannot regenerate: missing original request context.',
              ts: Date.now(),
            },
          });
          return;
        }

        const entry = sentPayloadByUserId.get(userId)!;
        const url = `${await getBackendBaseUrl()}/chat`;

        // Nudge the model to produce a different answer
        const prevPayload = entry.payload || {};
        const attempt = (prevPayload.retryCount ?? 0) + 1;
        const previousAssistantMsg =
          [...visibleHistory]
            .reverse()
            .find((m) => m.role === 'assistant' && m.triggeredByMessageId === userId)?.text ??
          '';

        const prevHistory = Array.isArray(prevPayload.history) ? prevPayload.history : [];
        // Exclude the assistant message we are regenerating so the LLM doesn't anchor too hard.
        const filteredHistory = prevHistory.filter(
          (m: any) => !(m?.role === 'assistant' && m?.triggeredByMessageId === userId)
        );

        const regenPayload = {
          ...prevPayload,
          history: filteredHistory,
          retryCount: attempt,
          regenerate: true,
          previousResponse: previousAssistantMsg,
        } as any;

        try {
          const res = await fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(regenPayload),
          });

          const data: any = await res.json().catch(() => ({}));
          const replyText: string =
            (typeof data?.response === 'string' && data.response) ||
            (typeof data?.reply === 'string' && data.reply) ||
            (typeof data?.text === 'string' && data.text) ||
            (typeof data?.error === 'string' && data.error) ||
            (await res.text().catch(() => '')) ||
            `(No response from ${url})`;

          let suggestionId: string | undefined;
          if (entry.isSuggestionMode && entry.selectionRange && entry.documentUri && res.ok) {
            suggestionId = `sg-${Date.now()}`;
            const suggestedCode: string =
              (typeof data?.suggestedCode === 'string' && data.suggestedCode) || replyText;

            suggestionStore.set(suggestionId, {
              documentUri: entry.documentUri,
              lineNumber: entry.selectionRange.start.line,
              replacement: stripMarkdownCodeBlocks(suggestedCode),
              selectionRange: {
                start: { line: entry.selectionRange.start.line, character: entry.selectionRange.start.character },
                end: { line: entry.selectionRange.end.line, character: entry.selectionRange.end.character },
              },
            });
          }

          const assistantMsg: ChatMessage = {
            id: `a-${Date.now()}`,
            role: res.ok ? 'assistant' : 'system',
            text: replyText,
            ts: Date.now(),
            mode: entry.mode,
            suggestionId,
            triggeredByMessageId: userId,
          };

          // Update cached payload so further regenerations build on the latest attempt
          sentPayloadByUserId.set(userId, {
            ...entry,
            payload: regenPayload,
          });

          recordVisible(assistantMsg);
          if (assistantMsg.role === 'assistant') {
            recordContext(assistantMsg);
          }

          webview.postMessage({
            type: entry.isSuggestionMode ? 'suggestion-receive' : 'chat-receive',
            message: assistantMsg,
          });
        } catch (e: any) {
          webview.postMessage({
            type: 'chat-receive',
            message: {
              id: `s-${Date.now()}`,
              role: 'system',
              text: `Request failed: ${e?.message || String(e)}`,
              ts: Date.now(),
            },
          });
        }
        return;
      }

      // 3) Chat / suggestion / summary
      if (msg.type !== 'chat-send') return;

      const userText: string = msg.message?.text ?? '';
      const selectedModel: string = msg.model ?? '';
      const mode: string = msg.message?.mode ?? 'chat';

      const isSuggestionMode = mode === 'get-suggestions';
      const isSummaryMode = mode === 'code-summary';

      // For suggestion/summary modes: capture selection from active editor
      let selectionRange: vscode.Range | undefined;
      let selectionCode = '';
      let documentUri = '';
      let fullFileContent = '';

      if (isSuggestionMode || isSummaryMode) {
        const editor = vscode.window.activeTextEditor;
        if (!editor) {
          vscode.window.showErrorMessage(
            isSuggestionMode
              ? 'No active editor for Get Suggestion.'
              : 'No active editor for Code Summary.'
          );
          return;
        }
        const document = editor.document;
        const sel = editor.selection;
        selectionRange = sel;
        selectionCode = document.getText(sel);
        documentUri = document.uri.toString();
        fullFileContent = document.getText();

        if (!selectionCode.trim()) {
          const errorMsg = isSuggestionMode
            ? 'Please select the code to get a suggestion for.'
            : 'Please select the code to summarize.';
          vscode.window.showErrorMessage(errorMsg);
          webview.postMessage({
            type: isSuggestionMode ? 'suggestion-receive' : 'chat-receive',
            message: {
              id: `s-${Date.now()}`,
              role: 'system',
              text: errorMsg,
              ts: Date.now(),
              mode,
            },
          });
          return;
        }
      }

// Don't proceed if it's just showing selection without user text
// (We allow empty message for suggestion or summary, but not for normal chat)
if (!userText.trim() && !isSuggestionMode && !isSummaryMode) {
  return;
}

      // Backend URL (resolve async)
      const baseUrl = await getBackendBaseUrl();
      const url = `${baseUrl}/chat`;

      try {
        // Build prompt for LLM
        let promptForLLM = userText;

        if ((isSuggestionMode || isSummaryMode) && selectionRange) {
          if (isSuggestionMode) {
            // Always include code context; use custom instructions if provided
            const baseInstructions = userText.trim() && userText !== 'Getting suggestions for the selected code...'
              ? `User instructions: ${userText.trim()}\n\n`
              : '';
            
            promptForLLM =
              baseInstructions +
              'You are a code transformation engine. ' +
              'The user selected a fragment of code from a file. ' +
              'Your task is to improve ONLY that fragment while preserving its original behavior and intent. ' +

              '\n\nSTRICT OUTPUT RULES:' +
              '\n- Output ONLY the improved code for the selected fragment.' +
              '\n- Do NOT include explanations, comments, markdown, backticks, or natural language.' +
              '\n- Do NOT repeat the original code unless no improvement is necessary.' +
              '\n- If no meaningful improvement is possible or you are unsure, return the ORIGINAL code unchanged.' +
              '\n- The output must be directly replaceable in the source file.' +

              '\n\nALLOWED IMPROVEMENTS (only if applicable):' +
              '\n- Improve readability and structure' +
              '\n- Improve robustness or correctness' +
              '\n- Fix obvious bugs' +
              '\n- Simplify logic without changing behavior' +

              '\n\nDISALLOWED:' +
              '\n- Changing public APIs' +
              '\n- Introducing new dependencies' +
              '\n- Changing behavior unless fixing a bug' +

              '\n\nConsider the full file ONLY as context (read-only).' +

              '\n\nFull file content:\n' + fullFileContent +
              '\n\nSelected code to improve:\n' + selectionCode;
          } else if (isSummaryMode) {
            // Always include code context; use custom question if provided
            const customQuestion = userText.trim() && userText !== 'Summarizing the selected code...'
              ? `User question: ${userText.trim()}\n\n`
              : '';
            
            promptForLLM =
              customQuestion +
              'You are a code analysis engine. ' +
              'The user selected a fragment of code from a file. ' +
              'Your task is to explain what this code does, based strictly on the code and its file context. ' +

              '\n\nSTRICT RULES:' +
              '\n- Do NOT speculate beyond what is directly inferable from the code.' +
              '\n- Do NOT repeat or quote the code.' +
              '\n- Do NOT include examples or pseudocode.' +
              '\n- Be concise, technical, and precise.' +

              '\n\nLENGTH CONSTRAINTS:' +
              '\n- Summary: exactly 1 sentence.' +
              '\n- Behavior: exactly 1 sentence.' +
              '\n- Effects: exactly 1 short sentence.' +

              '\n\nRESPONSE STRUCTURE (use exactly this format):' +
              '\n 1. **Summary**: <overall purpose of the code>' +
              '\n 2. **Behavior**: <core logic or decision-making>' +
              '\n 3. **Effects**: <return value and/or side effects>' +

              '\n\nUse the full file ONLY as context (read-only).' +

              '\n\nFull file content:\n' + fullFileContent +
              '\n\nSelected code:\n' + selectionCode;
          }
        }

        const userDisplayText: string = msg.message?.text ?? '';
        const userMsg: ChatMessage = {
          id: msg.message?.id || `u-${Date.now()}`,
          role: 'user',
          text: userDisplayText,
          ts: Date.now(),
          mode,
        };
        recordVisible(userMsg);
        recordContext(userMsg);

        const payload: any = {
          message: promptForLLM,
          model: selectedModel,
          mode,
          history: contextHistory.slice(-10),
          retryCount: 0,
        };

        if ((isSuggestionMode || isSummaryMode) && selectionRange) {
          payload.context = {
            kind: isSuggestionMode ? 'suggestion' : 'summary',
            code: selectionCode,
            fullFileContent: fullFileContent,
            documentUri,
            selection: {
              start: { line: selectionRange.start.line, character: selectionRange.start.character },
              end:   { line: selectionRange.end.line,   character: selectionRange.end.character },
            },
          };
        }

        const res = await fetch(url, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });

        sentPayloadByUserId.set(userMsg.id, {
          payload,
          mode,
          model: selectedModel,
          isSuggestionMode,
          isSummaryMode,
          selectionRange,
          documentUri,
        });

        const data: any = await res.json().catch(() => ({}));
        const replyText: string =
          (typeof data?.response === 'string' && data.response) ||
          (typeof data?.reply === 'string' && data.reply) ||
          (typeof data?.text === 'string' && data.text) ||
          (typeof data?.error === 'string' && data.error) ||
          (await res.text().catch(() => '')) ||
          `(No response from ${url})`;

        let suggestionId: string | undefined;
        if (isSuggestionMode && selectionRange && documentUri && res.ok) {
          suggestionId = `sg-${Date.now()}`;
          let suggestedCode: string =
            (typeof data?.suggestedCode === 'string' && data.suggestedCode) ||
            replyText; // fallback: treat reply as code

          // Strip markdown code blocks if present
          suggestedCode = stripMarkdownCodeBlocks(suggestedCode);

          suggestionStore.set(suggestionId, {
            documentUri,
            lineNumber: selectionRange.start.line,
            replacement: suggestedCode,
            selectionRange: {
              start: { line: selectionRange.start.line, character: selectionRange.start.character },
              end: { line: selectionRange.end.line, character: selectionRange.end.character },
            },
          });
        }

        const assistantMsg: ChatMessage = {
          id: `a-${Date.now()}`,
          role: res.ok ? 'assistant' : 'system',
          text: replyText,
          ts: Date.now(),
          mode,
          suggestionId,
          triggeredByMessageId: msg.message?.id,
        };

        recordVisible(assistantMsg);
        if (assistantMsg.role === 'assistant') {
          recordContext(assistantMsg);
        }

        webview.postMessage({
          type: isSuggestionMode ? 'suggestion-receive' : 'chat-receive',
          message: assistantMsg,
        });
      } catch (e: any) {
        webview.postMessage({
          type: 'chat-receive',
          message: {
            id: `s-${Date.now()}`,
            role: 'system',
            text: `Request failed: ${e?.message || String(e)}`,
            ts: Date.now(),
          },
        });
      }
    });


    view.onDidDispose(() => setAssistantWebviewRef(undefined));
  }
}

// Re-export used in extension.ts import (avoid circular import pitfalls)
export function setAssistantWebview(wv: vscode.Webview | undefined) {
  setAssistantWebviewRef(wv);
}

// Reset all session-local history (used on deactivate/restart).
export function resetSessionHistory() {
  visibleHistory.length = 0;
  contextHistory.length = 0;
}

async function forwardPrecommitStatusIfExists(statusFile: string, webview: vscode.Webview) {
  try {
    const buf = await fs.promises.readFile(statusFile, 'utf8');
    if (buf === lastPrecommitStatusRaw) {
      return; // duplicate event; ignore
    }
    lastPrecommitStatusRaw = buf;
    const data = JSON.parse(buf);
    if (data && data.event === 'started') {
      webview.postMessage({ type: 'precommit-started', files: Array.isArray(data.files) ? data.files : [] });
      return;
    }
    if (data && typeof data.status === 'string') {
      if (data.status === 'OK') {
        webview.postMessage({ type: 'precommit-complete', status: 'success', message: 'Review OK', warnings: data.warnings || [] });
      } else if (data.status === 'FAILED') {
        // Include file path for opening the file with issues
        const filePath = data.file_path || null;
        webview.postMessage({ 
          type: 'precommit-complete', 
          status: 'failed', 
          issues: data.issues || [], 
          message: 'Issues found', 
          warnings: data.warnings || [],
          filePath: filePath  // Include file path so UI can offer to open it
        });
        
        // Optionally open the file with issues automatically
        if (filePath && vscode.workspace.workspaceFolders) {
          const fullPath = path.join(vscode.workspace.workspaceFolders[0].uri.fsPath, filePath);
          try {
            const doc = await vscode.workspace.openTextDocument(fullPath);
            await vscode.window.showTextDocument(doc, { preview: false });
          } catch (e) {
            console.log(`Could not open file ${fullPath}:`, e);
          }
        }
      }
    }
  } catch {
    // ignore missing or malformed file
  }
}

async function findGitRoot(startPath: string): Promise<string | undefined> {
  if (!startPath) return undefined;
  return new Promise((resolve) => {
    const proc = cp.spawn('git', ['rev-parse', '--show-toplevel'], { cwd: startPath, stdio: ['ignore', 'pipe', 'pipe'] });
    let out = '';
    proc.stdout?.on('data', (d) => (out += d.toString()));
    proc.on('close', (code) => resolve(code === 0 && out.trim() ? out.trim() : undefined));
    proc.on('error', () => resolve(undefined));
  });
}
