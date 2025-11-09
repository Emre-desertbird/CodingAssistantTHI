<script setup lang="ts">
import { ref, inject, onMounted, onBeforeUnmount, watch, nextTick } from 'vue';

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  text: string;
}

const vscode = inject<any>('vscode');
const messages = ref<ChatMessage[]>([
  { id: 'm1', role: 'assistant', text: 'Welcome — this is your chat view.' }
]);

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

const sendChat = () => {
  const text = messageText.value && messageText.value.trim();
  if (!text) return;
  const msg: ChatMessage = { id: `u-${Date.now()}`, role: 'user', text };
  messages.value.push(msg);
  vscode?.postMessage({ type: 'chat-send', message: msg });
  const userText = text;
  messageText.value = '';
  setTimeout(() => {
    const reply: ChatMessage = { id: `a-${Date.now()}`, role: 'assistant', text: `Fake reply: I received your message — "${userText}"` };
    messages.value.push(reply);
    vscode?.postMessage({ type: 'chat-reply-local', message: reply });
  }, 700);
};

const onComposerKeydown = (ev: KeyboardEvent) => {
  if (ev.key === 'Enter' && !ev.shiftKey && !ev.metaKey && !ev.ctrlKey) {
    ev.preventDefault();
    sendChat();
  }
};

const onMessage = (ev: MessageEvent) => {
  const data = ev.data;
  if (!data || typeof data.type !== 'string') return;
  if (data.type === 'chat-receive' && data.message) messages.value.push(data.message as ChatMessage);
};

onMounted(() => window.addEventListener('message', onMessage));
onBeforeUnmount(() => window.removeEventListener('message', onMessage));
</script>

<template>
  <div class="chat-card" style="height:100%; padding:8px; box-sizing:border-box; display:flex; flex-direction:column;">
    <div class="chat-header"><div class="header-title">Chat</div></div>
    <div class="chat-window" style="flex:1 1 auto; overflow:auto; padding:10px; display:flex; flex-direction:column; gap:8px; min-height:0">
      <div v-for="m in messages" :key="m.id" class="chat-message" :class="m.role">
        <div class="chat-role">{{ m.role === 'user' ? 'You' : (m.role === 'assistant' ? 'Assistant' : 'System') }}</div>
        <div class="chat-text">{{ m.text }}</div>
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
.chat-role { font-size:12px; color:var(--muted); margin-bottom:4px }
.chat-text { white-space:pre-wrap; color:var(--vscode-editor-foreground) }
.chat-card { display:flex; flex-direction:column; height:100%; }
.chat-window { flex:1 1 auto; overflow:auto; padding:10px; display:flex; flex-direction:column; gap:8px; min-height:0 }
.chat-composer { flex:0 0 auto; display:flex; flex-direction:column; gap:6px; padding:8px; border-top:1px solid rgba(255,255,255,0.04); background:var(--vscode-editor-background); }
.composer-wrapper { display:flex; align-items:flex-end; gap:8px; }
.composer-textarea { flex:1; padding:10px; border-radius:10px; border:1px solid rgba(0,0,0,0.12); background:var(--vscode-editor-background); color:var(--vscode-editor-foreground); resize:none; overflow:hidden; min-height:34px; max-height:200px; font-family:inherit }
.send-btn { width:44px; height:36px; border-radius:8px; background:var(--vscode-button-background); color:var(--vscode-button-foreground); border:none; cursor:pointer; display:flex; align-items:center; justify-content:center; font-weight:600 }
.composer-hint { color:var(--muted); font-size:11px; margin-left:4px }
</style>
