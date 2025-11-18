<script setup lang="ts">
import { ref, inject, onMounted, onBeforeUnmount, watch, nextTick } from 'vue';
// Assistant cat icon used on assistant messages (right side)
const catIcon = new URL('../assets/cat-icon.svg', import.meta.url).toString();

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  text: string;
  ts?: number;
}

const vscode = inject<any>('vscode');
const messages = ref<ChatMessage[]>([
  { id: 'm1', role: 'assistant', text: 'Welcome — this is your chat view.', ts: Date.now() }
]);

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

const sendChat = () => {
  const text = messageText.value && messageText.value.trim();
  if (!text) return;
  // Capture user text before constructing the message object
  const userText = text;
  const msg: ChatMessage = { id: `u-${Date.now()}`, role: 'user', text: userText, ts: Date.now() };
  messages.value.push(msg);
  vscode?.postMessage({ type: 'chat-send', message: msg });
  messageText.value = '';
};

const onComposerKeydown = (ev: KeyboardEvent) => {
  if (ev.key === 'Enter' && !ev.shiftKey && !ev.metaKey && !ev.ctrlKey) {
    ev.preventDefault();
    sendChat();
  }
};

const onMessage = (ev: MessageEvent) => {
  const data = ev.data;
  if (data?.type === 'chat-receive' && data.message) {
    messages.value.push(data.message); // expects message.text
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
</script>

<template>
  <div class="chat-card card" lang="en" style="height:100%; padding:8px; box-sizing:border-box; display:flex; flex-direction:column;">
    <div ref="chatWindowRef" class="chat-window">
      <div v-for="m in messages" :key="m.id" class="chat-row" :class="m.role">
        <!-- User: bubble left, no avatar; small right gap for contrast -->
        <div v-if="m.role==='user'" class="row-inner user">
          <div class="bubble user"><div class="text" v-html="formatText(m)"></div></div>
        </div>
        <!-- Assistant: bubble right, icon right (cat) -->
        <div v-else-if="m.role==='assistant'" class="row-inner right">
          <div class="bubble assistant"><div class="text" v-html="formatText(m)"></div></div>
          <img :src="catIcon" class="avatar img" alt="Assistant" />
        </div>
        <!-- System: centered subtle -->
        <div v-else class="row-inner center">
          <div class="bubble system"><div class="text" v-html="formatText(m)"></div></div>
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
.chat-card { display:flex; flex-direction:column; height:100%; }
.chat-window { flex:1 1 auto; overflow:auto; padding:10px; display:flex; flex-direction:column; gap:10px; min-height:0 }

.chat-row { display:flex; }
.row-inner { display:flex; align-items:flex-end; gap:8px; max-width:88%; }
.row-inner.right { margin-left:auto; justify-content:flex-end; }
.row-inner.user { justify-content:flex-start; margin-right:40px; }
.row-inner.center { margin: 0 auto; justify-content:center; }

.avatar { width:22px; height:22px; }
.avatar.img { width:20px; height:20px; filter:drop-shadow(0 1px 1px rgba(0,0,0,0.25)); }

.bubble { padding:8px 10px; border-radius:12px; background:rgba(255,255,255,0.04); }
.bubble.user { background:linear-gradient(135deg, rgba(0,128,255,0.22), rgba(0,128,255,0.12)); border:1px solid rgba(0,128,255,0.35); }
.bubble.assistant { background:linear-gradient(135deg, rgba(100,255,160,0.22), rgba(100,255,160,0.12)); border:1px solid rgba(100,255,160,0.35); }
.bubble.system { background:rgba(255,255,255,0.06); border:1px dashed rgba(255,255,255,0.15); }

.text { white-space:pre-wrap; line-height:1.35; font-size:13px; hyphens:auto; overflow-wrap:anywhere; word-break:break-word; }

.chat-composer { flex:0 0 auto; display:flex; flex-direction:column; gap:6px; padding:8px; border-top:1px solid rgba(255,255,255,0.04); background:var(--vscode-editor-background); }
.composer-wrapper { display:flex; align-items:flex-end; gap:8px; }
.composer-textarea { flex:1; padding:10px; border-radius:10px; border:1px solid rgba(0,0,0,0.12); background:var(--vscode-editor-background); color:var(--vscode-editor-foreground); resize:none; overflow:hidden; min-height:34px; max-height:200px; font-family:inherit }
.send-btn { width:44px; height:36px; border-radius:8px; background:var(--vscode-button-background); color:var(--vscode-button-foreground); border:none; cursor:pointer; display:flex; align-items:center; justify-content:center; font-weight:600 }
.composer-hint { color:var(--muted); font-size:11px; margin-left:4px }
</style>
