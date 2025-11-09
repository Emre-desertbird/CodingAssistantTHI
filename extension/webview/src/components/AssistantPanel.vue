<script setup lang="ts">
import { ref, inject } from 'vue';
import TabChat from './ChatPanel.vue';

interface Suggestion {
  id: string;
  title: string;
  summary: string;
  diff?: string;
}

const vscode = inject<any>('vscode');
const status = ref('Ready');

// Test suggestions for development
// For productive usage you can replace this static array with
// dynamic suggestions from the extension host (postMessage -> this webview)
const suggestions = ref<Suggestion[]>([
  {
    id: '#S-001',
    title: 'Rename variable',
    summary: "Renamed 'res' → 'result' for better clarity",
    diff: `
-    const res = await fetch(url);
+    const result = await fetch(url);`
  },
  {
    id: '#S-002',
    title: 'Extract function',
    summary: 'Extracted duplicate logic into `formatResult()` to reduce repetition',
    diff: `
-    function format(a) { return a; }
-    // duplicated in two places
    +function formatResult(a) { return a; }
    `
  }
]);

const handleAction = (action: 'view' | 'accept' | 'reject', selected?: Suggestion) => {
  const payload = { type: 'suggestion-action', action, suggestion: selected ?? suggestions.value[0] };
  vscode?.postMessage(payload);
};
const activeTab = ref<'suggestions'|'chat'>('chat');

</script>

<template>
  <div class="assistant col" style="height:100%; min-height:0">
    <div class="card" style="padding:8px 8px 0 8px">
      <div class="row" style="justify-content:space-between">
        <strong>Coding Assistant</strong>
        <span style="color:var(--muted)">{{ status }}</span>
      </div>
      <div class="tabs">
        <button :class="['tab', {active: activeTab==='chat'}]" @click="activeTab='chat'">Chat</button>
        <button :class="['tab', {active: activeTab==='suggestions'}]" @click="activeTab='suggestions'">Suggestions</button>
      </div>
    </div>

    <div v-if="activeTab==='suggestions'" class="card" style="min-height:0; overflow:auto">
      <div class="suggestion-header">
        <div class="header-title">Suggestions</div>
        <div class="suggestion-count">{{ suggestions.length }}</div>
      </div>
      <div class="suggestion-item" v-for="s in suggestions" :key="s.id">
        <div class="suggestion-title">
          <span class="suggestion-id">{{ s.id }}</span>
          {{ s.title }}
        </div>
        <div class="suggestion-summary">
          {{ s.summary }}
        </div>
        <div class="suggestion-actions">
          <button class="action-btn action-view" @click="handleAction('view', s)">
            <span style="font-family: codicon">○</span> View Diff
          </button>
          <button class="action-btn action-accept" @click="handleAction('accept', s)">
            <span style="font-family: codicon">✓</span> Accept
          </button>
          <button class="action-btn action-reject" @click="handleAction('reject', s)">
            <span style="font-family: codicon">×</span> Reject
          </button>
        </div>
      </div>
    </div>

    <div v-else class="chat-tab-wrapper" style="flex:1 1 auto; height:100%; min-height:0; display:flex;">
      <TabChat />
    </div>
  </div>
</template>

<style scoped>
.tabs { display:flex; gap:6px; padding:8px 0 }
.tab { background:transparent; border:1px solid rgba(255,255,255,0.08); color:var(--vscode-editor-foreground); padding:6px 10px; border-radius:6px; cursor:pointer; font-size:12px }
.tab.active { background: rgba(255,255,255,0.06); border-color: rgba(255,255,255,0.12) }
.chat-tab-wrapper { flex:1 1 auto; min-height:0; }
</style>
