<script setup lang="ts">
import { ref, inject } from 'vue';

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
</script>

<template>
  <div class="assistant col">
    <div class="card">
      <div class="row" style="justify-content:space-between">
        <strong>AI Assistant</strong>
        <span style="color:var(--muted)">{{ status }}</span>
      </div>
    </div>

    <div class="card">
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
  </div>
</template>
