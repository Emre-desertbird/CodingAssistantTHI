<template>
  <div class="assistant col" style="height:100%; min-height:0; padding:8px">
    <ChatPanel />
  </div>
  </template>

<script lang="ts">
import ChatPanel from './components/ChatPanel.vue';
export default { components: { ChatPanel } };
</script>
