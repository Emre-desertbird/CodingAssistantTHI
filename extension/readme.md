## THI Coding Assistant (CAT)

A VS Code assistant view under the Activity Bar container "CAT" that provides chat, code suggestions/summaries for selections, manual reviews with inline fixes, model selection, and a managed pre-commit hook toggle.

### Features
- Assistant view under Activity Bar container "CAT" with a chat-first panel
- Modes: chat, get-suggestions for the current selection, and code-summary for the current selection
- Manual code review for the active file, with inline apply/skip actions for suggested fixes
- Model selector with backend auto-discovery (prefers server, falls back to local) and refresh control
- Pre-commit hook toggle in settings (enabled by default) to manage the managed git hook
- Session chat history (view vs. context clear options) and auto-scroll; Enter sends, Shift+Enter adds newline

### Develop
From the repository root, the extension lives in the `extension/` folder.

1) Build once (webview + extension)
```
cd extension
npm run build
```

2) Launch Extension Development Host
```
code --extensionDevelopmentPath=$(pwd)
```

### Using the view
- Open the "CAT" container in the Activity Bar (cat-like button)
- Use the mode menu in the composer to pick chat, get-suggestions (requires a selection), or code-summary (requires a selection)
- Use "Review Code" to run a manual review of the active file and apply/skip fixes inline
- Settings (gear) lets you toggle the managed pre-commit hook
- Enter sends, Shift+Enter adds a newline

### Notes
- The extension auto-discovers a backend (prefers the server endpoint, falls back to local). Use the refresh button if connectivity changes.
- Get-suggestions and code-summary require a text selection; manual review runs on the active file.
- Pre-commit hook is enabled by default and can be toggled in settings; results are shown in your terminal.\nHook test: 12/16/2025 17:01:12
\nHook enabled test: 12/16/2025 17:12:48
\nHook disabled (deactivation) test: 12/16/2025 17:13:03
\nHook re-enabled (activation) test: 12/16/2025 17:13:23
