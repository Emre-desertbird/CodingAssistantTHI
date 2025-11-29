<script setup lang="ts">
import { ref, inject, onMounted, onBeforeUnmount, watch, nextTick } from 'vue';

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  text: string;
  ts?: number;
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
  vscode?.postMessage({ type: 'chat-send', message: msg, model: selectedModel.value });
  messageText.value = '';
};

const onComposerKeydown = (ev: KeyboardEvent) => {
  if (ev.key === 'Enter' && !ev.shiftKey && !ev.metaKey && !ev.ctrlKey) {
    ev.preventDefault();
    sendChat();
  }
};

const refreshModels = () => {
  modelsLoading.value = true;
  vscode?.postMessage({ type: 'fetch-models' });
};

const onMessage = (ev: MessageEvent) => {
  const data = ev.data;
  if (data?.type === 'chat-receive' && data.message) {
    messages.value.push(data.message);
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
        id: `s-${Date.now()}`,
        role: 'system',
        text: `⚠️ ${data.warning}`,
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
    .replace(/'/g, '&#039;');
}

function formatText(m: ChatMessage): string {
  return escapeHtml(m.text).replace(/\n/g, '<br>');
}

function formatModelSize(size?: number): string {
  if (!size) return '';
  const gb = size / (1024 * 1024 * 1024);
  return `${gb.toFixed(1)}GB`;
}
</script>

<template>
  <div class="chat-card card" style="height:100%; padding:8px; box-sizing:border-box; display:flex; flex-direction:column;">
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
  <div ref="chatWindowRef" class="chat-window" style="flex:1 1 auto; overflow:auto; padding:10px; display:flex; flex-direction:column; gap:8px; min-height:0">
      <div v-for="m in messages" :key="m.id" class="chat-message" :class="m.role">
        <div class="bubble">
          <div class="meta">
            <span class="who" :class="m.role">
              <span class="icon" v-if="m.role==='assistant'">🤖</span>
              <span class="icon" v-else-if="m.role==='user'">🧑</span>
              <span class="icon" v-else>⚙️</span>
              <strong v-if="m.role==='assistant'">Assistant</strong>
              <em v-else-if="m.role==='system'">System</em>
              <span v-else class="you-label">You</span>
            </span>
            <span class="ts">{{ new Date(m.ts||Date.now()).toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'}) }}</span>
          </div>
          <div class="text" v-html="formatText(m)"></div>
        </div>
      </div>
    </div>
    <div class="chat-composer">
      <div class="composer-wrapper">
        <textarea ref="composerRef" v-model="messageText" @keydown="onComposerKeydown" placeholder="Type your message... (Enter to send)" rows="1" class="composer-textarea"></textarea>
        <button class="send-btn" @click="sendChat" aria-label="Send message">↵</button>
      </div>
      <div class="composer-hint">Enter to send • Shift+Enter for newline</div>
    </div>
  </div>
</template>

<style scoped>
.chat-header { display:flex; align-items:center; gap:10px; padding:8px 4px; flex-wrap:wrap; }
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
.bubble { max-width:100%; padding:8px 10px; border-radius:10px; background:rgba(255,255,255,0.04); display:flex; flex-direction:column; gap:4px; }
.chat-message.user .bubble { background:linear-gradient(135deg, rgba(0,128,255,0.25), rgba(0,128,255,0.15)); align-self:flex-end; }
.chat-message.assistant .bubble { background:linear-gradient(135deg, rgba(100,255,140,0.20), rgba(100,255,160,0.10)); }
.chat-message.system .bubble { background:rgba(255,255,255,0.06); border:1px dashed rgba(255,255,255,0.15); }
.meta { display:flex; align-items:center; justify-content:space-between; font-size:11px; }
.who { display:flex; align-items:center; gap:6px; }
.who .icon { font-size:14px; }
.who.assistant strong { color:#6cff9d; font-weight:600; }
.who.user .you-label { color:#4dabff; font-weight:600; }
.who.system em { color:#ffa640; font-style:italic; font-weight:600; }
.ts { color:var(--muted); opacity:0.7; }
.text { white-space:pre-wrap; line-height:1.35; font-size:13px; }
.chat-message.user .text { font-weight:500; }
.chat-message.assistant .text { font-style:normal; }
.chat-message.system .text { font-style:italic; }
.chat-card { display:flex; flex-direction:column; height:100%; }
.chat-window { flex:1 1 auto; overflow:auto; padding:10px; display:flex; flex-direction:column; gap:8px; min-height:0 }
.chat-composer { flex:0 0 auto; display:flex; flex-direction:column; gap:6px; padding:8px; border-top:1px solid rgba(255,255,255,0.04); background:var(--vscode-editor-background); }
.composer-wrapper { display:flex; align-items:flex-end; gap:8px; }
.composer-textarea { flex:1; padding:10px; border-radius:10px; border:1px solid rgba(0,0,0,0.12); background:var(--vscode-editor-background); color:var(--vscode-editor-foreground); resize:none; overflow:hidden; min-height:34px; max-height:200px; font-family:inherit }
.send-btn { width:44px; height:36px; border-radius:8px; background:var(--vscode-button-background); color:var(--vscode-button-foreground); border:none; cursor:pointer; display:flex; align-items:center; justify-content:center; font-weight:600 }
.composer-hint { color:var(--muted); font-size:11px; margin-left:4px }
</style>
