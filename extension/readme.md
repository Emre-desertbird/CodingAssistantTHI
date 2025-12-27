# THI Coding Assistant

<<<<<<< HEAD
AI-powered coding assistant for THI projects — chat with your backend models, get code suggestions, and generate clear summaries directly inside VS Code.

## What it does

THI Coding Assistant adds a dedicated **CAT** view in the Activity Bar. From there you can:

- **Chat** with an AI backend in a side panel
- **Get Suggestions** for selected code (improvements, refactors, best practices)
- **Generate Code Summary** for selected code (high-level explanation + key logic)
- **Manual Review** of the active file (actionable feedback / potential fixes)
- **Pre-commit Hook Toggle** (enable/disable a managed hook from the extension)
- **Backend Auto-Discovery** (prefers server backend, falls back to local)

## Quick Start

1. Install the extension.
2. Open the **CAT** icon in the Activity Bar.
3. Make sure your backend is reachable:
   - Server backend (preferred)
   - Local backend (fallback)

> If the backend is not reachable, the extension UI may still load, but actions that require model calls will fail.
=======
AI-powered coding assistant for Visual Studio Code that helps you write better code through intelligent chat, code review, and automated suggestions.
>>>>>>> 965e0863dc09716747311842f6247acd8b0db3fa

## Configuration

<<<<<<< HEAD
Backend URLs are defined in **`src/config.ts`**:

- `SERVER_BACKEND` — production / remote backend
- `LOCAL_BACKEND` — local development backend
=======
### Intelligent Chat Assistant
Ask coding questions, get explanations, and receive help with debugging directly in your editor.
>>>>>>> 965e0863dc09716747311842f6247acd8b0db3fa

### Code Improvement Suggestions
Select any code snippet to receive AI-powered improvement suggestions, optimization tips, and best practice recommendations.

### Code Summarization
Generate clear, concise summaries of selected code blocks or entire files to quickly understand complex code.

### Manual Code Review
Review your active file with AI assistance and receive inline fix suggestions.

<<<<<<< HEAD
# Launch extension in a debug window
code --extensionDevelopmentPath=$(pwd)

=======
### Pre-commit Hook Integration
Automatic code review before every commit. The extension integrates with git to help maintain code quality.

## Getting Started

1. Install the extension
2. Open the "CAT" icon in the Activity Bar (sidebar)
3. Start chatting or select code to get suggestions

## Usage

**Chat Mode**: Type your questions in the chat panel and receive instant AI responses.

**Code Suggestions**: Select code in your editor, click "Get Suggestions" in the assistant panel, and review the improvements.

**Code Summary**: Select code you want to understand and click "Summarize Code" to get a clear explanation.

**Manual Review**: Open a file you want to review, click "Review Current File", and see inline suggestions.

**Pre-commit Review**: Enable in VS Code settings under "THI Coding Assistant" to automatically review code before commits.

## Requirements

- Visual Studio Code 1.93.0 or higher
- THI VPN connection required during use: https://www.thi.de/service/it-service/vpn/

## About

Developed for students at Technische Hochschule Ingolstadt (THI) to enhance coding experience and learning.
- `SERVER_BACKEND` - Production backend
- `LOCAL_BACKEND` - Local development backend

See [main README](../README.md) for complete setup instructions.
>>>>>>> 965e0863dc09716747311842f6247acd8b0db3fa
