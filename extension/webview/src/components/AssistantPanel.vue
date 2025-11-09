<script setup lang="ts">
import { ref, inject } from 'vue';
import TabChat from './ChatPanel.vue';
const catTab = new URL('../assets/cat-tab.svg', import.meta.url).toString();
const sugTab = new URL('../assets/suggestions-tab.svg', import.meta.url).toString();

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
        <strong>Coding Assistant THI</strong>
        <span style="color:var(--muted)">{{ status }}</span>
      </div>
  <div class="tabs tabs-image" role="tablist">
        <div
          :class="['tab', 'tab-chat', {active: activeTab==='chat'}]"
          role="tab"
          tabindex="0"
          :aria-selected="activeTab==='chat'"
          @click="activeTab='chat'"
          @keydown.enter.space="activeTab='chat'"
        >
          <img :src="catTab" alt="Chat" class="tab-img" />
        </div>
        <div
          :class="['tab', 'tab-suggestions', {active: activeTab==='suggestions'}]"
          role="tab"
          tabindex="0"
          :aria-selected="activeTab==='suggestions'"
          @click="activeTab='suggestions'"
          @keydown.enter.space="activeTab='suggestions'"
        >
          <img :src="sugTab" alt="Suggestions" class="tab-img" />
        </div>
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
.tabs { display:flex; gap:10px; padding:10px 0 }
.tabs.tabs-image { gap:12px }
.tab {
  color: var(--vscode-editor-foreground);
  cursor: pointer;
  padding: 0;
  margin: 0;
  position: relative;
  height: 30px;
  display: inline-flex;
  align-items: center;
  user-select: none;
  -webkit-user-select: none;
}
.tab .tab-label {
  display: inline-block;
  padding: 6px 18px 6px 18px;
  transform: skewX(-18deg);
  border: 1px solid rgba(255,255,255,0.14);
  border-radius: 6px;
  background: linear-gradient(145deg, rgba(255,255,255,0.07), rgba(255,255,255,0.02));
  font-size: 12px;
  letter-spacing: 0.5px;
  position: relative;
  overflow: hidden;
}
.tab .tab-text { display:inline-block; transform:skewX(16deg) }
.tab .tab-icon { display:inline-flex; transform:skewX(18deg); margin-right:6px; color:currentColor; }
.tab .tab-icon svg { display:block; }

/* Image-based tabs */
.tab { flex:1 1 0; }
.tab-img { display:block; height:36px; width:100%; border-radius:8px; box-shadow:0 1px 3px rgba(0,0,0,0.25); object-fit:cover }
.tab:hover .tab-img { filter:brightness(1.06) contrast(1.03); transform:translateY(-0.5px); transition:all .15s ease; }
.tab:active .tab-img { transform:scale(0.985) translateY(0); filter:brightness(1.0) contrast(1.0); box-shadow:0 0 0 rgba(0,0,0,0) }
.tab.active .tab-img { outline:2px solid rgba(120,255,180,0.85); outline-offset:2px; box-shadow:0 0 0 2px rgba(0,0,0,0.25) inset }

/* Color variants */
.tab-chat .tab-label {
  background: linear-gradient(135deg, rgba(40,120,255,0.50), rgba(40,120,255,0.22));
  border-color: rgba(40,120,255,0.65);
}
.tab-suggestions .tab-label {
  background: linear-gradient(135deg, rgba(255,150,40,0.50), rgba(255,150,40,0.22));
  border-color: rgba(255,150,40,0.65);
}

/* Active state pops with brighter gradient and subtle shadow */
.tab.active .tab-label {
  background: linear-gradient(135deg, rgba(100,255,180,0.60), rgba(60,200,140,0.28));
  border-color: rgba(100,255,180,0.85);
  box-shadow: 0 0 0 1px rgba(0,0,0,0.35), 0 2px 9px rgba(0,0,0,0.25), inset 0 2px 8px rgba(0,0,0,0.25);
}
.tab:hover .tab-label { filter: brightness(1.12) contrast(1.05); }

/* Animated sheen */
.tab .tab-label:before {
  content: "";
  position: absolute;
  top: -50%;
  left: -60%;
  width: 140%;
  height: 200%;
  background: linear-gradient(120deg, rgba(255,255,255,0.15), rgba(255,255,255,0.02) 60%);
  transform: skewX(18deg) translateX(0);
  opacity: 0;
  transition: opacity 0.4s, transform 0.7s;
}
.tab:hover .tab-label:before { opacity: 0.35; transform: skewX(18deg) translateX(12%); }
.chat-tab-wrapper { flex:1 1 auto; min-height:0; }
</style>
