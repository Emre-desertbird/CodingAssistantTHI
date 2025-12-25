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
  fixItem?: {
    line: number;
    type: string;
    why: string;
    fix: string;
  };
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
const modes = ['get-suggestions','chat','code-summary'];
const selectedMode = ref('chat');
const showModeMenu = ref(false);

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

const chatWindowRef = ref<HTMLDivElement | null>(null);

const messageText = ref('');
const composerRef = ref<HTMLTextAreaElement | null>(null);

const adjustComposerHeight = () => {
  const el = composerRef.value;
  if (!el) return;
  el.style.height = 'auto';
  el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
};

watch(messageText, () => nextTick(() => adjustComposerHeight()));
onMounted(() => nextTick(() => adjustComposerHeight()));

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
  } catch (err) {
    console.error('Failed to request history:', err);
  }
});

const refreshModels = () => {
  modelsLoading.value = true;
  vscode?.postMessage({ type: 'fetch-models' });
};

const sendChat = () => {
  const raw = messageText.value ?? '';
  const text = raw.trim();
  const mode = selectedMode.value;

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

  // For get-suggestions mode, we allow empty text
  let userText = text || '';

  // For suggestion mode: add the "Getting suggestions..." message as user text
  if (mode === 'get-suggestions') {
    userText = 'Getting suggestions for the selected code...';
  }
  // For summary mode: add a friendly status text if user did not type anything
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

  // Show "Thinking..." placeholder for all modes
  const placeholder: ChatMessage = {
    id: `p-${Date.now()}`,
    role: 'assistant',
    text: 'Thinking...',
    ts: Date.now(),
    mode,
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
      text: text || '', // Send the actual user input (empty or instructions)
    },
  });

  messageText.value = '';
};


const onComposerKeydown = (ev: KeyboardEvent) => {
  if (ev.key === 'Enter' && !ev.shiftKey && !ev.metaKey && !ev.ctrlKey) {
    ev.preventDefault();
    sendChat();
  }
};

// Called when user selects a mode. Notifies host (view.ts) to run mode logic.
const onModeSelect = (newMode: string) => {
  selectedMode.value = newMode;
  showModeMenu.value = false;

  // Example: notify extension host when mode changes
  vscode?.postMessage({
    type: 'mode-action',
    action: 'switch-mode',
    mode: newMode,
    payload: { timestamp: Date.now() },
  });

  // TODO: Add UI feedback here if needed
};
function applySuggestion(id: string) {
  vscode?.postMessage({
    type: 'suggestion-apply',
    suggestionId: id,
  });
  
  // Mark suggestion as handled to hide buttons
  const msg = messages.value.find(m => m.suggestionId === id);
  if (msg) {
    msg.suggestionHandled = true;
  }
}

function denySuggestion(id: string) {
  // Mark suggestion as handled to hide buttons
  const msg = messages.value.find(m => m.suggestionId === id);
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
      messages.value.push({
        id: `precommit-failed-${Date.now()}`,
        role: 'system',
        text: `🚫 Pre-commit check found issues.`,
        ts: Date.now()
      });
      if (data.issues && data.issues.length) {
        for (const issue of data.issues) {
          messages.value.push({ id:`precommit-issue-${Date.now()}-${Math.random().toString(36).slice(2,7)}`, role:'system', text:`⚠️ ${issue}`, ts:Date.now() });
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
      // Show a summary message first
      messages.value.push({
        id: `review-summary-${Date.now()}`,
        role: 'assistant',
        text: `🔍 Found **${data.fixCount}** critical issue${data.fixCount !== 1 ? 's' : ''} to fix`,
        ts: Date.now()
      });
      // Add individual fix items
      for (const fix of data.fixes) {
        messages.value.push({
          id: fix.id,
          role: 'assistant',
          text: '',
          ts: Date.now(),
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

    if (thinking.value && lastThinkingId) {
      const idx = messages.value.findIndex((m) => m.id === lastThinkingId);
      if (idx !== -1) {
        messages.value[idx] = {
          ...messages.value[idx],
          text: incoming.text || messages.value[idx].text,
          mode: incoming.mode ?? messages.value[idx].mode,
          suggestionId: incoming.suggestionId ?? messages.value[idx].suggestionId,
        };
        thinking.value = false;
        lastThinkingId = null;
        return;
      }
    }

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
</script>

<template>
  <div class="chat-card card" lang="en" style="height:100%; box-sizing:border-box; display:flex; flex-direction:column;">
    <div ref="chatWindowRef" class="chat-window">
      <div v-for="m in messages" :key="m.id" class="chat-row" :class="m.role">
        <!-- Assistant: bubble left, no icon -->
<div v-if="m.role==='assistant'" class="row-inner assistant">
  <!-- Regular message bubble -->
  <div v-if="!m.fixItem" class="bubble assistant">
    <div class="text" v-html="formatText(m)"></div>

    <!-- Extra controls for Get Suggestion results -->
    <div
      v-if="m.mode === 'get-suggestions' && m.suggestionId && !m.suggestionHandled"
      class="suggestion-actions"
    >
      <button class="suggestion-btn apply" @click="applySuggestion(m.suggestionId)">
        Apply
      </button>
      <button class="suggestion-btn deny" @click="denySuggestion(m.suggestionId)">
        Deny
      </button>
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
    <div class="fix-actions">
      <button class="fix-btn apply" @click="applySuggestion(m.id)">Apply Fix</button>
      <button class="fix-btn deny" @click="denySuggestion(m.id)">Skip</button>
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
        <button class="clear-btn" @click="clearChat">Clear Chat</button>
        <button class="review-btn" @click="manualReview" :disabled="reviewing" :class="{reviewing}">
          <span v-if="!reviewing">Review Code</span>
          <span v-else>Reviewing...</span>
        </button>
        <div class="settings-wrapper">
          <button class="settings-btn" @click="showSettings = !showSettings" aria-label="Settings">⚙</button>
          <div v-if="showSettings" class="settings-panel">
            <div class="setting-item">
              <label>
                <span>pre-commit</span>
                <div class="toggle" :class="{on: preCommitEnabled}" @click="preCommitEnabled = !preCommitEnabled"></div>
              </label>
            </div>
          </div>
        </div>
      </div>
      <div class="model-selector-row">
        <select v-model="selectedModel" :disabled="modelsLoading" class="model-dropdown">
          <option value="" disabled>{{ modelsLoading ? 'Loading models...' : 'Select a model' }}</option>
          <option v-for="m in models" :key="m.name" :value="m.name">
            {{ m.name }} {{ m.parameter_size ? `(${m.parameter_size})` : '' }}
          </option>
        </select>
        <button @click="refreshModels" class="refresh-btn" :disabled="modelsLoading" title="Refresh models">🔄</button>
        <span v-if="modelsSource" :class="['source-badge', modelsSource]">{{ modelsSource }}</span>
      </div>
      <div class="composer-wrapper">
        <div class="composer-input-row">
          <textarea ref="composerRef" v-model="messageText" @keydown="onComposerKeydown" :placeholder="selectedMode === 'get-suggestions' ? 'Optional: add instructions for the suggestion (Enter to send)' : 'Type your message... (Enter to send)'" rows="1" class="composer-textarea"></textarea>
        </div>
        <div class="composer-controls-row">
          <div class="mode-select">
            <button class="mode-btn" @click="showModeMenu = !showModeMenu">{{ selectedMode }}</button>
            <div v-if="showModeMenu" class="mode-menu">
              <div v-for="m in modes" :key="m" class="mode-item" :class="{active: selectedMode===m}" @click="onModeSelect(m)">{{ m }}</div>
            </div>
          </div>
          <button class="send-btn" @click="sendChat" aria-label="Send message">↵</button>
        </div>
      </div>
      <div class="composer-hint">Enter to send • Shift+Enter for newline</div>
    </div>
  </div>
  </template>

<style scoped>
 .chat-card { display:flex; flex-direction:column; height:100%; margin:0 -8px; background:transparent; border:none; box-shadow:none; padding:0;}
 .chat-window { flex:1 1 auto; overflow-y:auto; overflow-x:hidden; padding:10px 10px; display:flex; flex-direction:column; gap:10px; min-height:0; box-sizing:border-box }

.model-selector-row { display:flex; align-items:center; gap:8px; padding:8px 10px; border-bottom:1px solid var(--vscode-panel-border); }
.model-dropdown { flex:1; padding:6px 10px; border:1px solid var(--vscode-input-border); background:var(--vscode-input-background); color:var(--vscode-input-foreground); border-radius:4px; font-size:12px; cursor:pointer; }
.model-dropdown:disabled { opacity:0.6; cursor:not-allowed; }
.refresh-btn { padding:4px 8px; border:1px solid var(--vscode-button-border); background:var(--vscode-button-background); color:var(--vscode-button-foreground); border-radius:4px; cursor:pointer; font-size:12px; }
.refresh-btn:hover:not(:disabled) { background:var(--vscode-button-hoverBackground); }
.refresh-btn:disabled { opacity:0.6; cursor:not-allowed; }
.source-badge { padding:4px 8px; border-radius:4px; font-size:11px; font-weight:500; }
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

.chat-composer { flex:0 0 auto; display:flex; flex-direction:column; gap:6px; padding:8px 0; border-top:1px solid rgba(255,255,255,0.04); background:var(--vscode-editor-background); }
.toolbar-row { display:flex; align-items:center; justify-content:space-between; margin-bottom:6px; position:relative; }
.clear-btn { background:rgba(255,255,255,0.07); color:var(--vscode-editor-foreground); border:1px solid rgba(255,255,255,0.18); padding:4px 10px; border-radius:8px; font-size:12px; cursor:pointer; }
.clear-btn:hover { background:rgba(255,255,255,0.12); }
.review-btn { background:linear-gradient(135deg, rgba(100,200,255,0.25), rgba(100,200,255,0.15)); color:var(--vscode-editor-foreground); border:1px solid rgba(100,200,255,0.45); padding:4px 12px; border-radius:8px; font-size:12px; cursor:pointer; font-weight:500; transition:.2s; }
.review-btn:hover:not(:disabled) { background:linear-gradient(135deg, rgba(100,200,255,0.35), rgba(100,200,255,0.20)); transform:translateY(-1px); }
.review-btn:disabled { opacity:0.6; cursor:not-allowed; }
.review-btn.reviewing { animation:pulse 1.5s ease-in-out infinite; }
@keyframes pulse { 0%, 100% { opacity:1; } 50% { opacity:0.6; } }
.settings-wrapper { position:relative; }
.settings-btn { width:30px; height:30px; border-radius:50%; background:linear-gradient(135deg, rgba(120,255,180,0.25), rgba(120,255,180,0.10)); border:1px solid rgba(120,255,180,0.55); cursor:pointer; display:flex; align-items:center; justify-content:center; font-size:16px; color:var(--vscode-editor-foreground); }
.settings-btn:hover { filter:brightness(1.1); }
.settings-panel { position:absolute; top:38px; right:0; background:var(--vscode-editor-background); border:1px solid rgba(255,255,255,0.12); border-radius:10px; padding:10px 12px; display:flex; flex-direction:column; gap:8px; min-width:140px; box-shadow:0 4px 14px rgba(0,0,0,0.35); }
.setting-item label { display:flex; align-items:center; justify-content:space-between; width:100%; font-size:12px; gap:10px; }
.toggle { width:34px; height:18px; background:rgba(255,255,255,0.15); border-radius:20px; position:relative; cursor:pointer; transition:.18s; }
.toggle:before { content:''; position:absolute; top:2px; left:2px; width:14px; height:14px; background:#fff; border-radius:50%; transition:.18s; }
.toggle.on { background:linear-gradient(135deg, rgba(100,255,160,0.60), rgba(60,200,140,0.50)); }
.toggle.on:before { transform:translateX(16px); }
.composer-wrapper { display:flex; flex-direction:column; gap:8px; }
.composer-input-row { display:block; }
.composer-controls-row { display:flex; align-items:center; justify-content:space-between; gap:8px; }
.composer-textarea { width:100%; padding:10px; border-radius:10px; border:1px solid rgba(0,0,0,0.12); background:var(--vscode-editor-background); color:var(--vscode-editor-foreground); resize:none; overflow:hidden; min-height:34px; max-height:200px; font-family:inherit; box-sizing:border-box; }
.mode-select { position:relative; }
.mode-btn { background:rgba(255,255,255,0.07); color:var(--vscode-editor-foreground); border:1px solid rgba(255,255,255,0.18); padding:8px 12px; border-radius:8px; font-size:12px; cursor:pointer; text-transform:capitalize; }
.mode-btn:hover { background:rgba(255,255,255,0.12); }
.mode-menu { position:absolute; bottom:44px; left:0; background:var(--vscode-editor-background); border:1px solid rgba(255,255,255,0.14); border-radius:8px; padding:6px 0; display:flex; flex-direction:column; gap:2px; min-width:150px; box-shadow:0 4px 12px rgba(0,0,0,0.30); }
.mode-item { padding:6px 12px; font-size:12px; cursor:pointer; text-transform:capitalize; }
.mode-item:hover { background:rgba(255,255,255,0.08); }
.mode-item.active { background:linear-gradient(135deg, rgba(120,200,255,0.16), rgba(80,160,240,0.10)); font-weight:600; }
.send-btn { width:44px; height:36px; border-radius:8px; background:var(--vscode-button-background); color:var(--vscode-button-foreground); border:none; cursor:pointer; display:flex; align-items:center; justify-content:center; font-weight:600 }
.composer-hint { color:var(--muted); font-size:11px; margin-left:4px }

/* Fix Item Styles */
.fix-item { background:linear-gradient(135deg, rgba(255,193,7,0.15), rgba(255,152,0,0.08)); border:1px solid rgba(255,193,7,0.4); border-radius:12px; padding:12px; max-width:600px; display:flex; flex-direction:column; gap:10px; margin:4px 0; }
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

.suggestion-actions { display:flex; gap:8px; margin-top:8px; justify-content:flex-end; }
.suggestion-btn { padding:5px 12px; border-radius:6px; font-size:12px; font-weight:500; cursor:pointer; border:none; transition:.15s; }
.suggestion-btn.apply { background:linear-gradient(135deg, rgba(100,255,160,0.45), rgba(60,200,140,0.35)); color: #eafff4; border:1px solid rgba(100,255,160,0.55); }
.suggestion-btn.apply:hover { background:linear-gradient(135deg, rgba(100,255,160,0.60), rgba(60,200,140,0.50)); transform:translateY(-1px); }
.suggestion-btn.deny { background: rgba(255,255,255,0.06); color: rgba(255,255,255,0.65); border:1px solid rgba(255,255,255,0.18); }
.suggestion-btn.deny:hover { background: rgba(255,255,255,0.12); color: rgba(255,255,255,0.85); }
</style>
