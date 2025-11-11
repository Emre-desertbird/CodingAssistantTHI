## THI Coding Assistant (CAT)

A VS Code extension that adds an assistant view to the Activity Bar. The container is named "CAT" and the view is "Coding Assistant THI" with two tabs: **Chat** and **Suggestions**.

### Features
- Assistant view under Activity Bar container "CAT"
- Two big, clickable buttons to switch between Chat and Suggestions
- Chat composer pinned at the bottom with Enter to send (Shift+Enter for newline)
- Auto-scroll to newest message
- Demo replies are local/fake for now (no backend call yet)

### Develop
From the repository root, the extension lives in the `extension/` folder.

1) Install deps
```
cd extension
npm install
```

2) Build once (webview + extension)
```
npm run build
```

3) Launch Extension Development Host
```
code --extensionDevelopmentPath=$(pwd)
```

### Using the view
- Open the "CAT" container in the Activity Bar (indicated by cat-like botton)
- Inside, pick "Chat" or "Suggestions" using the large buttons
- In Chat: type a message and press Enter to send

### Notes
- The Chat tab currently returns a local, simulated reply for demonstration.
- Backend integration can be wired later by posting messages from the webview to the extension and calling your API.