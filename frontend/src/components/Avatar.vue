<script setup>
/**
 * 圆形头像：昵称首字符 + 由成员 ID 映射出的颜色。
 */

import { computed } from 'vue';

import { avatarLetter, colorFromId } from '@/utils/color.js';

const props = defineProps({
    /** 成员 ID，用于生成稳定的颜色 */
    memberId: {
        type: String,
        default: '',
    },
    /** 昵称 */
    name: {
        type: String,
        default: '?',
    },
    /** 直径（像素） */
    size: {
        type: [Number, String],
        default: 34,
    },
});

const style = computed(() => ({
    width: `${props.size}px`,
    height: `${props.size}px`,
    background: colorFromId(props.memberId || props.name),
    fontSize: `${Math.max(11, Number(props.size) * 0.37)}px`,
}));

const letter = computed(() => avatarLetter(props.name));
</script>

<template>
    <span class="avatar-circle" :style="style">{{ letter }}</span>
</template>

<style scoped>
.avatar-circle {
    display: inline-grid;
    place-items: center;
    border-radius: 50%;
    color: #fff;
    font-weight: 800;
    user-select: none;
    flex: none;
    box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.16);
}
</style>
