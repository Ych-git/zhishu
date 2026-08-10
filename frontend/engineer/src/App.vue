<template>
  <AppLayout v-if="showLayout" />
  <router-view v-else />
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useUserStore } from '@/stores/user'
import AppLayout from '@/components/layout/AppLayout.vue'

const route = useRoute()
const userStore = useUserStore()

const showLayout = computed(() => {
  return route.path !== '/login' && userStore.isLoggedIn
})

onMounted(async () => {
  userStore.restoreSession()
  await userStore.fetchCurrentUser()
})
</script>

<style>
html, body, #app {
  margin: 0;
  padding: 0;
  height: 100%;
  font-family: var(--font-family);
}
</style>
