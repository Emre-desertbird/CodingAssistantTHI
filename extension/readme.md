### thi-coding-assistant (Mini Chat)

A minimal VS Code extension that adds a Chat icon to the sidebar and opens a simple chat panel.

### Quick Start (copy-paste order)

## Create + install dependencies
cd extension
npm install

## Build once
npm run compile

# (Optional) Watch for changes while developing
npm run watch

## Launch the Extension Development Host
Press F5 inside VS Code

## or run manually:
code --extensionDevelopmentPath=$(pwd)

# New VS-Code Window appears.
# Notice Chat Icon in sidebar

Open the Command Palette (Ctrl + Shift + P / Cmd + Shift + P)
→ run “Mini Chat: Open” or “Mini Chat: Toggle”

Or simply click the Chat icon in the Activity Bar.

## Configure Backend URL

In the Dev Host window open Settings (JSON) and add:

"miniChat.backendUrl": "http://localhost:3000/chat