<script setup>
/**
 * 全局提示条容器。
 */

import { toastState } from '@/state/toast.js';
</script>

<template>
    <div class="toast-stack">
        <div
            v-for="item in toastState.items"
            :key="item.id"
            class="toast"
            :data-kind="item.kind"
        >
            {{ item.message }}
        </div>
    </div>
</template>
