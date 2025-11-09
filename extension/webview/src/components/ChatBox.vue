<script setup lang="ts">
import { ref, inject } from 'vue';
const vscode = inject<any>('vscode');
const text = ref('');

const send = () => {
  vscode?.postMessage({ type: 'chat', text: text.value });
  text.value = '';
};
</script>

<template>
  <div class="row" style="padding:8px; border-top:1px solid var(--border)">
    <input v-model="text" placeholder="Type your message…" style="flex:1; background:var(--panel); color:var(--text); border:1px solid var(--border); border-radius:6px; padding:8px" />
    <button class="btn btn-primary" @click="send">Send</button>
  </div>
</template>
