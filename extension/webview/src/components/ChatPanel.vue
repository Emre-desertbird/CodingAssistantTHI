<script setup lang="ts">
import { ref, inject, onMounted, onBeforeUnmount, watch, nextTick } from 'vue';

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  text: string;
  ts?: number;
  mode?: string;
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
const preCommitEnabled = ref(true);
const errorFinderEnabled = ref(true);

// Watch for pre-commit toggle changes and notify extension
watch(preCommitEnabled, (newVal) => {
  vscode?.postMessage({ type: 'toggle-precommit', enabled: newVal });
});
const showSettings = ref(false);
const thinking = ref(false);
let lastThinkingId: string | null = null;

// Model selection
const models = ref<ModelInfo[]>([]);
const selectedModel = ref<string>('');
const modelsLoading = ref(true);
const modelsSource = ref<string>('');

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
onMounted(() => {
  nextTick(() => adjustComposerHeight());
  // Request models from backend
  vscode?.postMessage({ type: 'fetch-models' });
});

// Auto-scroll to bottom when messages change
watch(messages, () => {
  nextTick(() => {
    const el = chatWindowRef.value;
    if (el) el.scrollTop = el.scrollHeight;
  });
}, { deep: true });

const sendChat = () => {
  const text = messageText.value && messageText.value.trim();
  if (!text) return;
  if (!selectedModel.value) {
    messages.value.push({
      id: `s-${Date.now()}`,
      role: 'system',
      text: 'Please select a model first.',
      ts: Date.now()
    });
    return;
  }
  // Capture user text before constructing the message object
  const userText = text;
  const msg: ChatMessage = { id: `u-${Date.now()}`, role: 'user', text: userText, ts: Date.now() };
  messages.value.push(msg);
  const placeholder: ChatMessage = { id: `p-${Date.now()}`, role: 'assistant', text: 'Thinking...', ts: Date.now(), mode: selectedMode.value };
  messages.value.push(placeholder);
  lastThinkingId = placeholder.id;
  thinking.value = true;
  vscode?.postMessage({ type: 'chat-send', message: { ...msg, mode: selectedMode.value } });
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

const refreshModels = () => {
  modelsLoading.value = true;
  vscode?.postMessage({ type: 'fetch-models' });
};

const onMessage = (ev: MessageEvent) => {
  const data = ev.data;
  if (data?.type === 'chat-receive' && data.message) {
    if (thinking.value && lastThinkingId) {
      const idx = messages.value.findIndex(m => m.id === lastThinkingId);
      if (idx !== -1) {
        messages.value[idx] = { ...messages.value[idx], text: data.message.text || messages.value[idx].text };
        thinking.value = false;
        lastThinkingId = null;
        return;
      }
    }
    messages.value.push(data.message);
  }
  if (data?.type === 'models-loaded') {
    models.value = data.models || [];
    modelsSource.value = data.source || 'unknown';
    modelsLoading.value = false;

    // If backend provided no models, inject the offline fallback locally
    if (!models.value.length) {
      models.value = [{ name: 'qwen/qwen3-32b', parameter_size: '32B' }];
    }

    // Set default model if available, otherwise pick first available model
    if (data.default) {
      selectedModel.value = data.default;   // Always enforce fallback default
    } else {
      selectedModel.value = models.value[0].name;
    }

    if (data.warning) {
      messages.value.push({
        id: `s-${Date.now()}`,
        role: 'system',
        text: `${data.warning}`,
        ts: Date.now()
      });
    }
  }
};

onMounted(() => window.addEventListener('message', onMessage));
onBeforeUnmount(() => window.removeEventListener('message', onMessage));

// Simple safe formatter: escape HTML and convert newlines to <br>
function escapeHtml(s: string): string {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;');
}

// Insert soft hyphens into very long words to allow line breaks with '-'
function insertSoftHyphens(s: string, minLen = 16, chunk = 10): string {
  // Find sequences of non-whitespace at least minLen long and insert U+00AD every `chunk` chars
  return s.replace(new RegExp(`\\S{${minLen},}`, 'g'), (word) =>
    word.replace(new RegExp(`(.{${chunk}})`, 'g'), `$1\u00AD`)
  );
}

function formatText(m: ChatMessage): string {
  const escaped = escapeHtml(m.text);
  const hyphenated = insertSoftHyphens(escaped);
  return hyphenated.replace(/\n/g, '<br>');
}

function formatModelSize(size?: number): string {
  if (!size) return '';
  const gb = size / (1024 * 1024 * 1024);
  return `${gb.toFixed(1)}GB`;
}
</script>

<template>
  <div class="chat-card card" lang="en" style="height:100%; box-sizing:border-box; display:flex; flex-direction:column;">
    <div class="chat-header">
      <div class="header-title">Chat</div>
      <div class="model-selector">
        <select v-model="selectedModel" :disabled="modelsLoading" class="model-dropdown">
          <option value="" disabled>{{ modelsLoading ? 'Loading models...' : 'Select a model' }}</option>
          <option v-for="m in models" :key="m.name" :value="m.name">
            {{ m.name }} {{ m.parameter_size ? `(${m.parameter_size})` : '' }}
          </option>
        </select>
        <button @click="refreshModels" class="refresh-btn" :disabled="modelsLoading" title="Refresh models">🔄</button>
      </div>
      <div class="source-indicator" v-if="modelsSource">
        <span :class="['source-badge', modelsSource]">{{ modelsSource }}</span>
      </div>
    </div>
    <div ref="chatWindowRef" class="chat-window">
      <div v-for="m in messages" :key="m.id" class="chat-row" :class="m.role">
        <!-- Assistant: bubble left, no icon -->
        <div v-if="m.role==='assistant'" class="row-inner assistant">
          <div class="bubble assistant"><div class="text" v-html="formatText(m)"></div></div>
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
        <button class="clear-btn" @click="() => { messages = [{ id: 'm1', role: 'assistant', text: 'Chat cleared.', ts: Date.now() }] }">Clear Chat</button>
        <div class="settings-wrapper">
          <button class="settings-btn" @click="showSettings = !showSettings" aria-label="Settings">⚙</button>
          <div v-if="showSettings" class="settings-panel">
            <div class="setting-item">
              <label>
                <span>pre-commit</span>
                <div class="toggle" :class="{on: preCommitEnabled}" @click="preCommitEnabled = !preCommitEnabled"></div>
              </label>
            </div>
            <div class="setting-item">
              <label>
                <span>error finder</span>
                <div class="toggle" :class="{on: errorFinderEnabled}" @click="errorFinderEnabled = !errorFinderEnabled"></div>
              </label>
            </div>
          </div>
        </div>
      </div>
      <div class="composer-wrapper">
        <div class="composer-input-row">
          <textarea ref="composerRef" v-model="messageText" @keydown="onComposerKeydown" placeholder="Type your message... (Enter to send)" rows="1" class="composer-textarea"></textarea>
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
.chat-header { display:flex; align-items:center; gap:10px; padding:8px 4px; flex-wrap:wrap; }
 .chat-card { display:flex; flex-direction:column; height:100%; margin:0 -8px; background:transparent; border:none; box-shadow:none; padding:0;}
 .chat-window { flex:1 1 auto; overflow:auto; padding:10px 0; display:flex; flex-direction:column; gap:10px; min-height:0 }
.header-title { font-weight:600; font-size:14px; }
.model-selector { display:flex; align-items:center; gap:6px; flex:1; }
.model-dropdown { 
  flex:1; 
  padding:6px 10px; 
  border-radius:6px; 
  border:1px solid rgba(255,255,255,0.15); 
  background:var(--vscode-dropdown-background, #3c3c3c); 
  color:var(--vscode-dropdown-foreground, #fff); 
  font-size:12px;
  cursor:pointer;
}
.model-dropdown:disabled { opacity:0.6; cursor:not-allowed; }
.refresh-btn { 
  padding:4px 8px; 
  border-radius:4px; 
  border:none; 
  background:var(--vscode-button-secondaryBackground, #3a3d41); 
  cursor:pointer; 
  font-size:12px;
}
.refresh-btn:hover { background:var(--vscode-button-secondaryHoverBackground, #45494e); }
.refresh-btn:disabled { opacity:0.5; cursor:not-allowed; }
.source-indicator { font-size:11px; }
.source-badge { 
  padding:2px 8px; 
  border-radius:10px; 
  font-weight:500; 
  text-transform:uppercase;
  font-size:10px;
}
.source-badge.ollama { background:rgba(100,255,140,0.2); color:#6cff9d; }
.source-badge.groq { background:rgba(255,166,64,0.2); color:#ffa640; }

.chat-row { display:flex; }
 .row-inner { display:flex; align-items:flex-end; gap:8px; width:100%; }
 .row-inner.right { margin-left:auto; justify-content:flex-end; padding-left:16px; }
 .row-inner.assistant { justify-content:flex-start; padding-right:16px; }
.row-inner.center { margin: 0 auto; justify-content:center; }

 .bubble { padding:8px 10px; border-radius:12px; background:rgba(255,255,255,0.04); max-width:calc(100% - 40px); }
.bubble.user { background:linear-gradient(135deg, rgba(0,128,255,0.22), rgba(0,128,255,0.12)); border:1px solid rgba(0,128,255,0.35); }
.bubble.assistant { background:linear-gradient(135deg, rgba(100,255,160,0.22), rgba(100,255,160,0.12)); border:1px solid rgba(100,255,160,0.35); }
.bubble.system { background:rgba(255,255,255,0.06); border:1px dashed rgba(255,255,255,0.15); }

.text { white-space:pre-wrap; line-height:1.35; font-size:13px; hyphens:auto; overflow-wrap:anywhere; word-break:break-word; }

.chat-composer { flex:0 0 auto; display:flex; flex-direction:column; gap:6px; padding:8px 0; border-top:1px solid rgba(255,255,255,0.04); background:var(--vscode-editor-background); }
.toolbar-row { display:flex; align-items:center; justify-content:space-between; margin-bottom:6px; position:relative; }
.clear-btn { background:rgba(255,255,255,0.07); color:var(--vscode-editor-foreground); border:1px solid rgba(255,255,255,0.18); padding:4px 10px; border-radius:8px; font-size:12px; cursor:pointer; }
.clear-btn:hover { background:rgba(255,255,255,0.12); }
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
</style>
