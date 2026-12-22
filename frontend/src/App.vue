<script setup lang="ts">
import { protectedViewBlocked } from '@/router'
</script>

<template>
  <RouterView v-if="!protectedViewBlocked" />
</template>
