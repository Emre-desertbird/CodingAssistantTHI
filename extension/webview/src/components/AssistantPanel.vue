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

// Test suggestion for development
const suggestion = ref<Suggestion>({
  id: '#S-102',
  title: 'Rename variable',
  summary: "Renamed 'res' → 'result' for better clarity",
  diff: `
-    const res = await fetch(url);
+    const result = await fetch(url);`
});

const handleAction = (action: 'view' | 'accept' | 'reject') => {
  vscode?.postMessage({ type: 'suggestion-action', action, suggestion: suggestion.value });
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
        <div class="suggestion-count">1</div>
      </div>
      <div class="suggestion-item">
        <div class="suggestion-title">
          <span class="suggestion-id">{{ suggestion.id }}</span>
          {{ suggestion.title }}
        </div>
        <div class="suggestion-summary">
          {{ suggestion.summary }}
        </div>
        <div class="suggestion-actions">
          <button class="action-btn action-view" @click="handleAction('view')">
            <span style="font-family: codicon">○</span> View Diff
          </button>
          <button class="action-btn action-accept" @click="handleAction('accept')">
            <span style="font-family: codicon">✓</span> Accept
          </button>
          <button class="action-btn action-reject" @click="handleAction('reject')">
            <span style="font-family: codicon">×</span> Reject
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
