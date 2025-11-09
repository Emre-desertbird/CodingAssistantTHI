<script setup lang="ts">
import { onMounted, ref, inject } from 'vue';
const vscode = inject<any>('vscode');
const status = ref('Ready');
const history = ref<string[]>([]);

onMounted(() => {
  window.addEventListener('message', (e) => {
    const msg = e.data;
    if (msg?.type === 'status') status.value = msg.message;
    if (msg?.type === 'chat-reply') history.value.push(msg.text);
  });
});
</script>

<template>
  <div class="assistant col" style="padding:8px">
    <div class="card">
      <div class="row" style="justify-content:space-between">
        <strong>AI Assistant</strong>
        <span style="color:var(--muted)">{{ status }}</span>
      </div>
    </div>

    <div class="card">
      <strong>Suggestions</strong>
      <ul style="margin-top:6px">
        <li>#S-102 Rename variable — <a href="#">View Diff</a> · <a href="#">Accept</a> · <a href="#">Reject</a></li>
        <li>#S-103 Add null-check — <a href="#">View Diff</a> · <a href="#">Accept</a> · <a href="#">Reject</a></li>
      </ul>
    </div>

    <div class="card">
      <strong>Chat History</strong>
      <div v-for="(m,i) in history" :key="i" style="margin-top:6px">{{ m }}</div>
    </div>
  </div>
</template>
