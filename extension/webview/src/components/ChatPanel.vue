<script setup lang="ts">
import { ref, inject, onMounted, onBeforeUnmount, watch, nextTick } from 'vue';
import { marked } from 'marked';
import DOMPurify from 'dompurify';

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  text: string;
  ts?: number;
  mode?: string;
  suggestionId?: string;
  suggestionHandled?: boolean;
  triggeredByMessageId?: string; // ID of the user message that triggered this assistant response
  fixItem?: {
    line: number;
    type: string;
    why: string;
    fix: string;
  };
  fixId?: string;
  isThinking?: boolean; // Flag for showing animated thinking indicator
}

interface ModelInfo {
  name: string;
  size?: number;
  parameter_size?: string;
  family?: string;
}

const vscode = inject<any>('vscode');
const messages = ref<ChatMessage[]>([
  { id: 'm1', role: 'assistant', text: 'Welcome — select a model and start chatting!', ts: Date.now() }
]);
const selectedMode = ref('chat');

// Model selection
const models = ref<ModelInfo[]>([]);
const selectedModel = ref<string>('');
const modelsLoading = ref(true);
const modelsSource = ref<string>('');
const preCommitEnabled = ref(true);

// Watch for pre-commit toggle changes and notify extension
watch(preCommitEnabled, (newVal) => {
  vscode?.postMessage({ type: 'toggle-precommit', enabled: newVal });
});
const showSettings = ref(false);
const thinking = ref(false);
const reviewing = ref(false);
let lastThinkingId: string | null = null;
const cancelledRequests = new Map<string, string>(); // Map<thinkingId, userMessageId>

const chatWindowRef = ref<HTMLDivElement | null>(null);

const messageText = ref('');
const composerRef = ref<HTMLTextAreaElement | null>(null);


// Auto-scroll to bottom when messages change
watch(messages, () => {
  nextTick(() => {
    const el = chatWindowRef.value;
    if (el) el.scrollTop = el.scrollHeight;
  });
}, { deep: true });

// Load chat history and models from backend on mount
onMounted(async () => {
  try {
    vscode?.postMessage({
      type: 'load-history-request',
    });
    vscode?.postMessage({
      type: 'fetch-models',
    });
    // Request precommit status explicitly on mount to sync UI
    vscode?.postMessage({
      type: 'precommit-status-request'
    });
  } catch (err) {
    console.error('Failed to request history:', err);
  }
});

const refreshModels = () => {
  modelsLoading.value = true;
  vscode?.postMessage({ type: 'fetch-models' });
};


const sendChat = () => {
  const mode = selectedMode.value;
  const raw = messageText.value ?? '';
  const text = raw.trim();

  // Validate model selection
  if (!selectedModel.value) {
    messages.value.push({
      id: `s-${Date.now()}`,
      role: 'system',
      text: 'Please select a model first.',
      ts: Date.now()
    });
    return;
  }

  // For chat mode: block empty or whitespace-only messages
  if (mode === 'chat' && !text) {
    return;
  }



  // For get-suggestions/code-summary: if input is present, always allow sending
  let userText = text || '';
  if (mode === 'get-suggestions' && !text) {
    userText = 'Getting suggestions for the selected code...';
  }
  if (mode === 'code-summary' && !text) {
    userText = 'Summarizing the selected code...';
  }

  const msg: ChatMessage = {
    id: `u-${Date.now()}`,
    role: 'user',
    text: userText,
    ts: Date.now(),
    mode,
  };

  messages.value.push(msg);

  // Show animated thinking indicator for all modes
  const placeholder: ChatMessage = {
    id: `p-${Date.now()}`,
    role: 'assistant',
    text: '',
    ts: Date.now(),
    mode,
    triggeredByMessageId: msg.id,
    isThinking: true, // Special flag for thinking state
  };

  messages.value.push(placeholder);
  lastThinkingId = placeholder.id;
  thinking.value = true;

  vscode?.postMessage({
    type: 'chat-send',
    mode,
    model: selectedModel.value,
    message: {
      ...msg,
      text: userText, // Send the user-visible text (including defaults)
    },
  });

  messageText.value = '';
};

const cancelThinking = (messageId?: string) => {
  const idToCancel = messageId || lastThinkingId;
  if (idToCancel) {
    // Find the thinking message to get its triggeredByMessageId
    const thinkingMsg = messages.value.find((m) => m.id === idToCancel);
    if (thinkingMsg && thinkingMsg.triggeredByMessageId) {
      // Store both IDs for matching later
      cancelledRequests.set(idToCancel, thinkingMsg.triggeredByMessageId);
      
      // Notify backend to remove this from history
      vscode?.postMessage({
        type: 'cancel-thinking',
        thinkingId: idToCancel,
        userMessageId: thinkingMsg.triggeredByMessageId,
      });
    }
    // Remove the thinking message from UI
    const idx = messages.value.findIndex((m) => m.id === idToCancel);
    if (idx !== -1) {
      messages.value.splice(idx, 1);
    }
  }
  // Clear thinking state IMMEDIATELY for responsive UI
  thinking.value = false;
  lastThinkingId = null;
  messageText.value = '';
};

const regenerateResponse = (assistantMessage: ChatMessage) => {
  if (!assistantMessage.triggeredByMessageId) {
    console.warn('Cannot regenerate: no triggeredByMessageId');
    return;
  }

  // Don't allow regenerating while already thinking
  if (thinking.value) {
    console.warn('Already processing a request');
    return;
  }

  // Find the original user message
  const userMsg = messages.value.find(m => m.id === assistantMessage.triggeredByMessageId);
  if (!userMsg) {
    console.warn('Cannot regenerate: user message not found');
    return;
  }

  // Remove the assistant message being regenerated
  const idx = messages.value.findIndex(m => m.id === assistantMessage.id);
  if (idx !== -1) {
    messages.value.splice(idx, 1);
  }

  // Create and add thinking placeholder
  const placeholder: ChatMessage = {
    id: `p-${Date.now()}`,
    role: 'assistant',
    text: '',
    ts: Date.now(),
    mode: userMsg.mode,
    triggeredByMessageId: userMsg.id,
    isThinking: true,
  };

  messages.value.push(placeholder);
  lastThinkingId = placeholder.id;
  thinking.value = true;

  // Ask extension to regenerate
  vscode?.postMessage({
    type: 'regenerate-request',
    userMessageId: userMsg.id,
    mode: userMsg.mode || 'chat',
    model: selectedModel.value,
  });
};

// Listen for selection check result from extension
onMounted(() => {
  window.addEventListener('message', (ev: MessageEvent) => {
    const data = ev.data;
    if (data?.type === 'selection-check-result') {
      const { hasSelection, mode } = data;
      if (!hasSelection) {
        messages.value.push({
          id: `s-${Date.now()}`,
          role: 'system',
          text: mode === 'get-suggestions'
            ? 'Please select code in the editor or enter instructions.'
            : 'Please select code in the editor or enter a question.',
          ts: Date.now()
        });
        return;
      }
      // If selection exists, trigger sendChat again (now it will pass the check)
      // But prevent infinite loop by passing a flag
      sendChatWithSelectionOverride();
    }
  });
});

// Helper to allow sendChat to proceed when selection is present
let selectionOverride = false;
function sendChatWithSelectionOverride() {
  selectionOverride = true;
  sendChat();
  selectionOverride = false;
}


const onComposerKeydown = (ev: KeyboardEvent) => {
  if (ev.key === 'Enter' && !ev.shiftKey && !ev.metaKey && !ev.ctrlKey) {
    ev.preventDefault();
    sendChat();
  }
};

function setMode(mode: string) {
  if (selectedMode.value === mode) {
    selectedMode.value = 'chat'; // toggle off to default
  } else {
    selectedMode.value = mode;
  }
  vscode?.postMessage({
    type: 'mode-action',
    action: 'switch-mode',
    mode: selectedMode.value,
    payload: { timestamp: Date.now() },
  });
}
function applySuggestion(id: string) {
  vscode?.postMessage({
    type: 'suggestion-apply',
    suggestionId: id,
  });
  
  // Mark suggestion as handled to hide buttons
  const msg = messages.value.find(m => m.suggestionId === id || m.fixId === id);
  if (msg) {
    msg.suggestionHandled = true;
  }
}

function denySuggestion(id: string) {
  // Mark suggestion as handled to hide buttons
  const msg = messages.value.find(m => m.suggestionId === id || m.fixId === id);
  if (msg) {
    msg.suggestionHandled = true;
  }
}

const onMessage = (ev: MessageEvent) => {
  const data = ev.data;

  // Handle history load response
  if (data?.type === 'load-history-response' && Array.isArray(data.history)) {
    if (data.history.length > 0) {
      messages.value = data.history;
    }
    return;
  }

  if (data?.type === 'clear-history-response') {
    if (data.ok) {
      const text = data.clearedContext
        ? 'Chat cleared. Conversation context deleted.'
        : 'Chat cleared from view. Context kept for this session.';
      messages.value = [
        { id: `c-${Date.now()}`, role: 'system', text, ts: Date.now() }
      ];
    }
    return;
  }

  if (data?.type === 'models-loaded') {
    models.value = data.models || [];
    modelsSource.value = data.source || 'unknown';
    modelsLoading.value = false;
    // Set default model if available
    if (data.default && !selectedModel.value) {
      selectedModel.value = data.default;
    } else if (models.value.length > 0 && !selectedModel.value) {
      selectedModel.value = models.value[0].name;
    }
    if (data.warning) {
      messages.value.push({
        id: `w-${Date.now()}`,
        role: 'system',
        text: data.warning,
        ts: Date.now()
      });
    }
    return;
  }

  if (data?.type === 'precommit-status') {
    // Sync toggle with extension state
    const enabled = !!data.enabled;
    preCommitEnabled.value = enabled;
    return;
  }

  if (data?.type === 'precommit-started') {
    const files = Array.isArray(data.files) ? data.files : [];
    messages.value.push({
      id: `precommit-started-${Date.now()}`,
      role: 'system',
      text: `⏳ Pre-commit started for ${files.length} file${files.length===1?'':'s'}`,
      ts: Date.now()
    });
    return;
  }

  if (data?.type === 'precommit-complete') {
    if (data.status === 'success') {
      messages.value.push({
        id: `precommit-success-${Date.now()}`,
        role: 'system',
        text: `✅ Pre-commit check passed.`,
        ts: Date.now()
      });
      if (data.warnings && data.warnings.length) {
        for (const w of data.warnings) {
          messages.value.push({ id:`precommit-warn-${Date.now()}-${Math.random().toString(36).slice(2,7)}`, role:'system', text:`ℹ️ ${w}`, ts:Date.now() });
        }
      }
    } else if (data.status === 'failed') {
      // Pre-commit failed - show actionable error with helpful suggestions
      const filePath = data.filePath || 'unknown file';
      messages.value.push({
        id: `precommit-failed-${Date.now()}`,
        role: 'system',
        text: `🚫 **Pre-commit blocked** - Critical issues found in \`${filePath}\`\n\n💡 **What to do:**\n1. **Fix manually** - Issues are listed below\n2. **Request suggestions** - Type: "suggest fixes for ${filePath}"\n3. **Override** (not recommended) - Run: \`git commit --no-verify\`\n4. **Disable pre-commit** - Toggle off in extension panel`,
        ts: Date.now()
      });
      if (data.issues && data.issues.length) {
        for (const issue of data.issues) {
          // Parse issues that might contain ISSUE/LOCATION/FIX format
          const issueText = typeof issue === 'string' ? issue : JSON.stringify(issue);
          messages.value.push({ 
            id:`precommit-issue-${Date.now()}-${Math.random().toString(36).slice(2,7)}`, 
            role:'assistant', 
            text:`⚠️ ${issueText}`, 
            ts:Date.now() 
          });
        }
      }
      if (data.warnings && data.warnings.length) {
        for (const w of data.warnings) {
          messages.value.push({ id:`precommit-warn-${Date.now()}-${Math.random().toString(36).slice(2,7)}`, role:'system', text:`ℹ️ ${w}`, ts:Date.now() });
        }
      }
    }
    return;
  }

  if (data?.type === 'manual-review-response') {
    reviewing.value = false;
    if (data.message) {
      messages.value.push(data.message);
      return;
    }
    if (data.fixes && data.fixes.length > 0) {
      // Remove only previous fix items and review summaries
      messages.value = messages.value.filter(m => !m.fixItem && !m.id.startsWith('review-summary-'));
      
      // Show a summary message first
      messages.value.push({
        id: `review-summary-${Date.now()}`,
        role: 'assistant',
        text: `🔍 Found **${data.fixCount}** critical issue${data.fixCount !== 1 ? 's' : ''} to fix`,
        ts: Date.now()
      });
      
      // Add individual fix items with stable IDs
      for (const fix of data.fixes) {
        messages.value.push({
          id: fix.id, // Use stable ID from backend
          role: 'assistant',
          text: '',
          ts: Date.now(),
          fixId: fix.id, // Use same stable ID
          fixItem: {
            line: fix.line,
            type: fix.type,
            why: fix.why,
            fix: fix.fix
          }
        });
      }
      
      if (data.sourceInfo) {
        messages.value.push({
          id: `source-info-${Date.now()}`,
          role: 'system',
          text: data.sourceInfo,
          ts: Date.now()
        });
      }
    }
    return;
  }

  // (Removed old 'precommit-complete' UI handling; hook logs to terminal only)

  if ((data?.type === 'chat-receive' || data?.type === 'suggestion-receive') && data.message) {
    const incoming = data.message as ChatMessage;

    // FIRST: Check if we're currently thinking and this is the response
    if (thinking.value && lastThinkingId) {
      // Check if this thinking was cancelled
      if (cancelledRequests.has(lastThinkingId)) {
        cancelledRequests.delete(lastThinkingId);
        thinking.value = false;
        lastThinkingId = null;
        return; // Discard cancelled response
      }
      
      // Not cancelled - replace the thinking placeholder with actual response
      const idx = messages.value.findIndex((m) => m.id === lastThinkingId);
      if (idx !== -1) {
        messages.value[idx] = {
          id: `m-${Date.now()}`,
          role: incoming.role ?? 'assistant',
          text: incoming.text || '',
          ts: Date.now(),
          mode: incoming.mode,
          suggestionId: incoming.suggestionId,
          triggeredByMessageId: messages.value[idx].triggeredByMessageId,
        };
        thinking.value = false;
        lastThinkingId = null;
        return;
      }
    }

    // SECOND: Check if this is a late response for a cancelled request
    // Match by triggeredByMessageId (the user message that triggered this response)
    if (incoming.triggeredByMessageId) {
      // Check if any cancelled request was for this user message
      for (const [thinkingId, userMsgId] of cancelledRequests.entries()) {
        if (userMsgId === incoming.triggeredByMessageId) {
          // This is a response to a cancelled request - discard it
          cancelledRequests.delete(thinkingId);
          return;
        }
      }
      
      // Not cancelled - check if there's already a response for this user message
      const existingIdx = messages.value.findIndex(
        (m) => m.role === 'assistant' && m.triggeredByMessageId === incoming.triggeredByMessageId
      );
      if (existingIdx !== -1) {
        // Already have a response, ignore duplicate
        return;
      }
    }
    
    // Clean up old cancelled requests (keep last 5 to handle edge cases)
    if (cancelledRequests.size > 5) {
      const entries = Array.from(cancelledRequests.entries());
      cancelledRequests.clear();
      // Keep only the most recent ones
      entries.slice(-5).forEach(([k, v]) => cancelledRequests.set(k, v));
    }

    // THIRD: No thinking state and no existing message - add it
    messages.value.push(incoming);
  }
};

const clearChat = () => {
  // Request backend to clear history
  vscode?.postMessage({
    type: 'clear-history-request',
  });
};

const manualReview = () => {
  // Request manual code review of current selection
  reviewing.value = true;
  vscode?.postMessage({
    type: 'manual-review-request',
  });
};


onMounted(() => window.addEventListener('message', onMessage));
onBeforeUnmount(() => window.removeEventListener('message', onMessage));

// Render markdown from the LLM safely
marked.setOptions({ breaks: true });

function breakLongWords(text: string, minLen = 16, chunk = 10): string {
  return text.replace(new RegExp(`\\S{${minLen},}`, 'g'), (word) =>
    word.replace(new RegExp(`(.{${chunk}})`, 'g'), `$1\u00AD`)
  );
}

function insertSoftHyphensInHtml(html: string): string {
  if (typeof document === 'undefined') return html;
  const container = document.createElement('div');
  container.innerHTML = html;
  const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
  let node = walker.nextNode();
  while (node) {
    node.nodeValue = breakLongWords(node.nodeValue || '');
    node = walker.nextNode();
  }
  return container.innerHTML;
}

function formatText(m: ChatMessage): string {
  const raw = m.text ?? '';
  // Use parseInline for single-line messages, parse for multi-line
  const hasMultipleLines = raw.includes('\n');
  const html = hasMultipleLines ? String(marked.parse(raw)) : String(marked.parseInline(raw));
  const safe = DOMPurify.sanitize(html);
  return insertSoftHyphensInHtml(safe).trim();
}

function isLastAssistantMessage(msgId: string): boolean {
  // Find the last assistant message
  for (let i = messages.value.length - 1; i >= 0; i--) {
    if (messages.value[i].role === 'assistant') {
      return messages.value[i].id === msgId;
    }
  }
  return false;
}
</script>

<template>
  <div class="chat-card card" lang="en" style="height:100%; box-sizing:border-box; display:flex; flex-direction:column; position:relative;">
    <div ref="chatWindowRef" class="chat-window">
      <!-- Floating trash button overlay -->
      <button class="clear-chat-overlay-btn" @click="clearChat" title="Clear chat history" aria-label="Clear chat history">
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M2 4h12M5 4V2.5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1V4M3 4h10v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V4Z" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </button>
      <div v-for="m in messages" :key="m.id" class="chat-row" :class="m.role">
        <!-- Assistant: bubble left, no icon -->
<div v-if="m.role==='assistant'" class="row-inner assistant">
  <!-- Regular message bubble -->
  <div v-if="!m.fixItem" class="bubble assistant">
    <!-- Thinking indicator - compact inline -->
    <div v-if="m.isThinking" class="thinking-wrapper">
      <span class="thinking-text">Thinking</span>
      <div class="thinking-spinner"></div>
    </div>
    <!-- Regular text -->
    <div v-else class="text" v-html="formatText(m)"></div>

    <!-- Bottom action buttons (only for last assistant message, not while thinking) -->
    <div v-if="isLastAssistantMessage(m.id) && !m.isThinking" class="bottom-actions">
      <!-- Regenerate button -->
      <button 
        v-if="m.triggeredByMessageId" 
        class="regenerate-btn" 
        @click="regenerateResponse(m)" 
        :disabled="thinking"
        title="Regenerate response" 
        aria-label="Regenerate response"
      >
        ↻
      </button>
      <template v-if="m.mode === 'get-suggestions' && m.suggestionId && !m.suggestionHandled">
        <button class="suggestion-btn apply" @click="applySuggestion(m.suggestionId)">
          Apply
        </button>
        <button class="suggestion-btn deny" @click="denySuggestion(m.suggestionId)">
          Deny
        </button>
      </template>
    </div>
  </div>
  
  <!-- Fix item display -->
  <div v-else-if="m.fixItem" class="fix-item">
    <div class="fix-header">
      <span class="fix-type" :class="m.fixItem.type.toLowerCase().replace(/_/g, '-')">{{ m.fixItem.type }}</span>
      <span class="fix-line">Line {{ m.fixItem.line }}</span>
    </div>
    <div class="fix-body">
      <p class="fix-why">{{ m.fixItem.why }}</p>
      <pre class="fix-code"><code>{{ m.fixItem.fix }}</code></pre>
    </div>
    <div v-if="!m.suggestionHandled" class="fix-actions">
      <button class="fix-btn apply" @click="applySuggestion(m.fixId || m.id)">Apply Fix</button>
      <button class="fix-btn deny" @click="denySuggestion(m.fixId || m.id)">Skip</button>
    </div>
  </div>
</div>

        <!-- User: bubble right, no avatar; small left gap for contrast -->
        <div v-else-if="m.role==='user'" class="row-inner right">
          <div class="bubble user"><div class="text" v-html="formatText(m)"></div></div>
        </div>
        <!-- System: centered subtle -->
        <div v-else class="row-inner center">
          <div class="bubble system"><div class="text" v-html="formatText(m)"></div></div>
        </div>
      </div>
    </div>
    <div class="chat-composer">
      <div class="toolbar-row">
        <div class="toolbar-left">
          <button class="review-btn-outlined" @click="manualReview" :disabled="reviewing" :class="{reviewing}" title="Review the current open file for critical issues (security, infinite loops, crashes)" aria-label="Review Code">
            <svg width="14" height="14" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg" style="margin-right:4px;">
              <path d="M8 1a7 7 0 1 0 0 14A7 7 0 0 0 8 1Z" stroke="currentColor" stroke-width="1.2"/>
              <path d="M8 5v4M8 12h.01" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>
            </svg>
            <span v-if="!reviewing">Review Code</span>
            <span v-else>Reviewing...</span>
          </button>
        </div>
        <div class="toolbar-right">
          <div class="precommit-toggle-group" title="Enable or disable automatic code review before each commit. If enabled, your code will be reviewed for issues before every Git commit.">
            <span class="precommit-label-compact">Pre-commit</span>
            <button class="precommit-toggle-compact" :class="{on: preCommitEnabled}" @click="preCommitEnabled = !preCommitEnabled">
              <span class="toggle-indicator" v-if="preCommitEnabled">✔</span>
              <span class="toggle-indicator" v-else>✖</span>
            </button>
          </div>
        </div>
      </div>
      <div class="model-selector-row">
        <select v-model="selectedModel" :disabled="modelsLoading" class="model-dropdown">
          <option value="" disabled>{{ modelsLoading ? 'Loading models...' : 'Select a model' }}</option>
          <option v-if="models.length > 0" value="auto" class="auto-option">Auto (select best for feature)</option>
          <option v-for="m in models" :key="m.name" :value="m.name">
            {{ m.name }} {{ m.parameter_size ? `(${m.parameter_size})` : '' }}
          </option>
        </select>
        <button @click="refreshModels" class="refresh-btn" :disabled="modelsLoading" title="Refresh models">↻</button>
        <span v-if="modelsSource" :class="['source-badge', modelsSource]">{{ modelsSource }}</span>
      </div>
      <div class="composer-wrapper">
        <div class="composer-input-row">
          <textarea ref="composerRef" v-model="messageText" @keydown="onComposerKeydown"
            :disabled="false"
            :placeholder="
              selectedMode === 'get-suggestions' ? 'Instructions for the suggestion (optional)'
              : selectedMode === 'code-summary' ? 'Question about the selected code (optional)'
              : 'Type a message…'
            "
            rows="2" class="composer-textarea"></textarea>
        </div>
        <div class="composer-controls-row">
          <div class="mode-switch-group" role="group" aria-label="Mode switch">
            <button class="mode-switch" :class="{active: selectedMode==='get-suggestions'}" @click="setMode('get-suggestions')" title="Get Suggestions: Improve selected code">Get Suggestions</button>
            <button class="mode-switch" :class="{active: selectedMode==='code-summary'}" @click="setMode('code-summary')" title="Code Summary: Summarize selected code">Code Summary</button>
          </div>
          <!-- Send/Cancel button -->
          <button
            v-if="!thinking"
            class="send-btn"
            @click="sendChat"
            :disabled="selectedMode === 'chat' && !messageText.trim()"
            aria-label="Send message"
            title="Send"
          >
            <svg width="16" height="16" viewBox="0 0 22 22" fill="none" xmlns="http://www.w3.org/2000/svg" style="display:block; margin-left:2px;">
              <path d="M3.5 18.5L18.5 11L3.5 3.5V9.5L14.5 11L3.5 12.5V18.5Z" fill="none" stroke="var(--vscode-icon-foreground, var(--vscode-editor-foreground))" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </button>
          <button v-else class="cancel-btn-primary" @click="cancelThinking()" aria-label="Cancel" title="Cancel (Esc)">
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg" style="display:block;">
              <path d="M2 2L14 14M14 2L2 14" stroke="var(--vscode-icon-foreground, var(--vscode-editor-foreground))" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </button>
        </div>
      </div>
      <div class="composer-hint">Enter to send • Shift+Enter for newline</div>
    </div>
  </div>
  </template>

<style scoped>
 .chat-card { display:flex; flex-direction:column; height:100%; margin:0 -8px; background:transparent; border:none; box-shadow:none; padding:0;}
 
 /* Floating trash button overlay on chat window */
 .clear-chat-overlay-btn { position:fixed; width:24px; height:24px; border-radius:4px; background:rgba(0,0,0,0.5); color:var(--vscode-icon-foreground, var(--vscode-editor-foreground)); border:1px solid rgba(255,255,255,0.12); cursor:pointer; display:flex; align-items:center; justify-content:center; transition:all 0.15s; flex-shrink:0; z-index:10; top:10px; right:8px; }
 .clear-chat-overlay-btn:hover { background:rgba(0,0,0,0.7); border-color:rgba(255,255,255,0.25); transform:scale(1.08); }
 .clear-chat-overlay-btn:active { background:rgba(0,0,0,0.8); }
 .chat-window { flex:1 1 auto; overflow-y:auto; overflow-x:hidden; padding:10px 6px 10px 10px; display:flex; flex-direction:column; gap:10px; min-height:0; box-sizing:border-box; scrollbar-width:thin; scrollbar-gutter:stable; }

.model-selector-row { display:flex; align-items:center; gap:6px; padding:6px 8px; border-bottom:1px solid var(--vscode-panel-border); }
.model-dropdown { flex:1; min-width:0; }
.source-badge { margin-left:6px; }
.refresh-btn { margin-left:6px; }
.model-dropdown { flex:1; padding:4px 8px; border:1px solid var(--vscode-input-border); background:var(--vscode-input-background); color:var(--vscode-input-foreground); border-radius:4px; font-size:12px; cursor:pointer; font-family:inherit; }
.model-dropdown:disabled { opacity:0.6; cursor:not-allowed; }
.refresh-btn { width:24px; height:24px; border-radius:4px; background:transparent; color:var(--vscode-foreground); border:1px solid var(--vscode-panel-border); cursor:pointer; display:flex; align-items:center; justify-content:center; font-size:14px; transition:background 0.15s; }
.refresh-btn:hover:not(:disabled) { background:var(--vscode-list-hoverBackground); }
.refresh-btn:disabled { opacity:0.6; cursor:not-allowed; }
.source-badge { padding:3px 6px; border-radius:4px; font-size:11px; font-weight:500; }
.source-badge.ollama { background:#4CAF50; color:white; }
.source-badge.groq { background:#FF9800; color:white; }
.source-badge.error { background:#F44336; color:white; }
.source-badge.unknown { background:#9E9E9E; color:white; }

.chat-row { display:flex; }
 .row-inner { display:flex; align-items:flex-end; gap:8px; width:100%; }
 .row-inner.right { margin-left:auto; justify-content:flex-end; padding-left:16px; }
 .row-inner.assistant { justify-content:flex-start; padding-right:16px; }
.row-inner.center { margin: 0 auto; justify-content:center; }

 .bubble { padding:8px 10px; border-radius:12px; background:rgba(255,255,255,0.04); max-width:82%; display:inline-block; box-sizing:border-box; }
.bubble.user { background:linear-gradient(135deg, rgba(0,128,255,0.22), rgba(0,128,255,0.12)); border:1px solid rgba(0,128,255,0.35); }
.bubble.assistant { background:linear-gradient(135deg, rgba(100,255,160,0.22), rgba(100,255,160,0.12)); border:1px solid rgba(100,255,160,0.35); }
.bubble.system { background:rgba(255,255,255,0.06); border:1px dashed rgba(255,255,255,0.15); }

.text { white-space:pre-wrap; line-height:1.35; font-size:13px; hyphens:auto; overflow-wrap:anywhere; word-break:break-word; }
.text :deep(p), .text :deep(ul), .text :deep(ol), .text :deep(pre), .text :deep(blockquote), .text :deep(h1), .text :deep(h2), .text :deep(h3), .text :deep(h4), .text :deep(h5), .text :deep(h6) { margin: 0; padding: 0; }
.text :deep(p + p), .text :deep(ul + p), .text :deep(ol + p), .text :deep(pre + p) { margin-top: 8px; }

/* Ensure markdown blocks don’t overflow bubbles */
.text :deep(*) { max-width: 100%; box-sizing: border-box; }
.text :deep(pre) { background: rgba(0,0,0,0.20); border-radius:8px; padding:8px 10px; overflow-x:auto; white-space: pre; margin:8px 0; }
.text :deep(code) { font-family: var(--vscode-editor-font-family, Consolas, monospace); font-size: 12px; white-space: pre-wrap; word-break: break-word; }
.text :deep(blockquote) { background: rgba(0,0,0,0.18); border-left: 4px solid rgba(255,255,255,0.25); padding:8px 10px; margin:8px 0; border-radius:8px; }
.text :deep(ul), .text :deep(ol) { padding-left: 20px; }

.chat-composer { flex:0 0 auto; display:flex; flex-direction:column; gap:6px; padding:8px 0; border-top:1px solid rgba(255,255,255,0.04); background:var(--vscode-editor-background); overflow:hidden; }
.toolbar-row { display:flex; align-items:center; justify-content:space-between; gap:6px; padding:6px 8px; position:relative; width:100%; box-sizing:border-box; margin-bottom:0; }
.toolbar-left { flex:0 0 auto; display:flex; align-items:center; gap:6px; }
.toolbar-right { flex:1 0 auto; display:flex; justify-content:flex-end; align-items:center; gap:6px; }
.clear-btn { background:rgba(255,255,255,0.07); color:var(--vscode-editor-foreground); border:1px solid rgba(255,255,255,0.18); padding:4px 10px; border-radius:4px; font-size:12px; cursor:pointer; font-family:inherit; font-weight:500; transition:background 0.15s; }
.clear-btn:hover { background:rgba(255,255,255,0.12); }
.review-btn { background:linear-gradient(135deg, rgba(100,200,255,0.25), rgba(100,200,255,0.15)); color:var(--vscode-editor-foreground); border:1px solid rgba(100,200,255,0.45); padding:4px 10px; border-radius:4px; font-size:12px; cursor:pointer; font-weight:500; transition:background 0.15s; font-family:inherit; }
.review-btn:hover:not(:disabled) { background:linear-gradient(135deg, rgba(100,200,255,0.35), rgba(100,200,255,0.20)); }
.review-btn:disabled { opacity:0.6; cursor:not-allowed; }
.review-btn.reviewing { animation:pulse 1.5s ease-in-out infinite; }
.review-btn-outlined { background:transparent; color:var(--vscode-editor-foreground); border:1px solid rgba(255,255,255,0.18); padding:4px 10px; border-radius:4px; font-size:12px; cursor:pointer; font-weight:500; transition:all 0.15s; font-family:inherit; display:flex; align-items:center; justify-content:center; white-space:nowrap; flex-shrink:0; }
.review-btn-outlined:hover:not(:disabled) { border-color:rgba(255,255,255,0.35); background:rgba(255,255,255,0.06); }
.review-btn-outlined:disabled { opacity:0.6; cursor:not-allowed; }
.review-btn-outlined.reviewing { animation:pulse 1.5s ease-in-out infinite; }
.precommit-toggle-group { display:flex; align-items:center; gap:4px; flex-shrink:0; }
.precommit-toggle-compact { width:22px; height:22px; border-radius:4px; border:1px solid var(--vscode-panel-border); background:var(--vscode-editor-background); display:flex; align-items:center; justify-content:center; cursor:pointer; transition:background 0.15s, border 0.15s; font-size:12px; padding:0; }
.precommit-toggle-compact.on { background:linear-gradient(135deg, rgba(100,255,160,0.18), rgba(60,200,140,0.10)); border-color:rgba(100,255,160,0.45); }
.toggle-indicator { font-size:12px; color:var(--vscode-editor-foreground); line-height:1; }
.precommit-label-compact { color:var(--vscode-editor-foreground); font-size:12px; font-weight:500; font-family:inherit; white-space:nowrap; }
.composer-wrapper { display:flex; flex-direction:column; gap:6px; }
.composer-input-row { display:block; }
.composer-controls-row { display:flex; align-items:center; justify-content:space-between; gap:6px; }
.composer-textarea { width: 100%; padding: 6px 8px; border-radius: 4px; border: 1px solid rgba(0,0,0,0.12); background: var(--vscode-editor-background); color: var(--vscode-editor-foreground); /* Fixed size + scroll for long prompts */height: 88px; min-height: 88px; max-height: 88px; overflow-y: auto; overflow-x: hidden; resize: none; font-family: inherit; font-size: 12px; box-sizing: border-box;}
.composer-textarea:disabled { opacity: 0.6; cursor: not-allowed; }
.mode-switch-group { display:inline-flex; align-items:center; background:var(--vscode-input-background); border:1px solid var(--vscode-panel-border); border-radius:4px; overflow:hidden; }
.mode-switch { background:transparent; color:var(--vscode-editor-foreground); border:none; padding:4px 12px; font-size:12px; cursor:pointer; font-weight:500; transition:background 0.15s, color 0.15s; outline:none; font-family:inherit; }
.mode-switch.active { background:linear-gradient(135deg, rgba(120,200,255,0.18), rgba(80,160,240,0.10)); color:var(--vscode-input-foreground); font-weight:600; }
.mode-switch:not(.active):hover { background:rgba(255,255,255,0.10); }
.send-btn {
  width:24px;
  height:24px;
  border-radius:4px;
  background:var(--vscode-button-background);
  color:var(--vscode-icon-foreground, var(--vscode-editor-foreground));
  border:none;
  cursor:pointer;
  display:flex;
  align-items:center;
  justify-content:center;
  transition:background 0.15s, color 0.15s;
  font-size:13px;
  margin-left:3px;
  padding:0;
}
.send-btn:hover:not(:disabled) {
  background:var(--vscode-button-hoverBackground);
  color:var(--vscode-button-foreground);
}
.send-btn:disabled {
  opacity:0.6;
  cursor:not-allowed;
}
.cancel-btn-primary {
  width:24px;
  height:24px;
  border-radius:4px;
  background:var(--vscode-button-background);
  color:var(--vscode-icon-foreground, var(--vscode-editor-foreground));
  border:none;
  cursor:pointer;
  display:flex;
  align-items:center;
  justify-content:center;
  transition:background 0.15s, color 0.15s;
  font-size:13px;
  margin-left:3px;
  padding:0;
}
.cancel-btn-primary:hover {
  background:var(--vscode-button-hoverBackground);
  color:var(--vscode-button-foreground);
}
.composer-hint { color:var(--muted); font-size:11px; margin-left:4px; font-family:inherit; }

/* Thinking wrapper - compact inline */
.thinking-wrapper {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 2px 0;
}

.thinking-text {
  font-size: 13px;
  color: var(--vscode-editor-foreground);
  font-weight: 500;
}

/* Small spinning circle */
.thinking-spinner {
  width: 10px;
  height: 10px;
  border: 1.5px solid rgba(255, 255, 255, 0.2);
  border-top-color: var(--vscode-editor-foreground);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

/* Fix Item Styles */
.fix-item { background: linear-gradient(135deg, rgba(255,193,7,0.15), rgba(255,152,0,0.08)); border: 1px solid rgba(255,193,7,0.4); border-radius: 12px; padding: 12px; max-width: 82%; display: inline-block; box-sizing: border-box; margin: 4px 0; }
.fix-header { display:flex; align-items:center; gap:10px; justify-content:space-between; }
.fix-type { padding:3px 10px; border-radius:4px; font-size:11px; font-weight:600; text-transform:uppercase; letter-spacing:0.5px; }
.fix-type.security { background:linear-gradient(135deg, rgba(244,67,54,0.6), rgba(211,47,47,0.5)); color:#fff; }
.fix-type.logic-error { background:linear-gradient(135deg, rgba(255,152,0,0.6), rgba(245,127,23,0.5)); color:#fff; }
.fix-type.dangerous-practice { background:linear-gradient(135deg, rgba(255,193,7,0.6), rgba(255,111,0,0.5)); color:#fff; }
.fix-line { font-size:12px; font-weight:500; color:rgba(255,255,255,0.7); }
.fix-body { display:flex; flex-direction:column; gap:8px; }
.fix-why { margin:0; font-size:13px; color:rgba(255,255,255,0.85); line-height:1.4; }
.fix-code { background:rgba(0,0,0,0.3); border-radius:6px; padding:8px 10px; font-size:12px; line-height:1.4; margin:0; overflow-x:auto; color:#00ff88; font-family:var(--vscode-editor-font-family, Consolas, monospace); border:1px solid rgba(0,255,136,0.2); }
.fix-actions { display:flex; gap:8px; justify-content:flex-end; }
.fix-btn { padding:5px 12px; border-radius:6px; font-size:12px; font-weight:500; cursor:pointer; border:none; transition:.15s; }
.fix-btn.apply { background:linear-gradient(135deg, rgba(255,193,7,0.55), rgba(255,152,0,0.45)); color:#fff; border:1px solid rgba(255,193,7,0.65); }
.fix-btn.apply:hover { background:linear-gradient(135deg, rgba(255,193,7,0.75), rgba(255,152,0,0.65)); transform:translateY(-1px); }
.fix-btn.deny { background:rgba(255,255,255,0.08); color:rgba(255,255,255,0.7); border:1px solid rgba(255,255,255,0.15); }
.fix-btn.deny:hover { background:rgba(255,255,255,0.12); }

.suggestion-actions { display:flex; gap:5px; margin-top:6px; justify-content:flex-end; }
.suggestion-btn { padding:4px 10px; border-radius:4px; font-size:12px; font-weight:500; cursor:pointer; border:none; transition:background 0.15s; font-family:inherit; }
.suggestion-btn.apply { background:linear-gradient(135deg, rgba(100,255,160,0.45), rgba(60,200,140,0.35)); color: #eafff4; border:1px solid rgba(100,255,160,0.55); }
.suggestion-btn.apply:hover { background:linear-gradient(135deg, rgba(100,255,160,0.60), rgba(60,200,140,0.50)); }
.suggestion-btn.deny { background: rgba(255,255,255,0.06); color: rgba(255,255,255,0.65); border:1px solid rgba(255,255,255,0.18); }
.suggestion-btn.deny:hover { background: rgba(255,255,255,0.12); color: rgba(255,255,255,0.85); }

.bottom-actions { display:flex; gap:5px; margin-top:6px; align-items:center; }
.regenerate-btn { padding:4px 10px; border-radius:4px; font-size:12px; font-weight:500; cursor:pointer; border:1px solid rgba(255,255,255,0.12); transition:background 0.15s; background:rgba(255,255,255,0.05); color:rgba(255,255,255,0.6); flex-shrink:0; font-family:inherit; }
.regenerate-btn:hover { background:rgba(255,255,255,0.12); color:rgba(255,255,255,0.9); }

@keyframes pulse { 0%, 100% { opacity:1; } 50% { opacity:0.6; } }
</style>
