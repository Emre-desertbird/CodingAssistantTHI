<template>
  <div class="layout">
    <TopBar />
    <div class="content">
      <div class="card" style="height:100%">
        <em>Editor area</em>
      </div>
    </div>
  </div>
  <ChatBox />
</template>

<script lang="ts">
import TopBar from './components/TopBar.vue';
import ChatBox from './components/ChatBox.vue';
export default { components: { TopBar, ChatBox } };
</script>
