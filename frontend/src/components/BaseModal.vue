<script setup>
/**
 * 通用模态框：遮罩、标题、关闭按钮、Esc 关闭。
 */

import { onBeforeUnmount, onMounted } from 'vue';

import AppIcon from './AppIcon.vue';

defineProps({
    /** 标题 */
    title: {
        type: String,
        default: '',
    },
    /** 是否显示 */
    open: {
        type: Boolean,
        default: false,
    },
});

const emit = defineEmits(['close']);

/**
 * 按下 Esc 时关闭。
 *
 * @param {KeyboardEvent} event 键盘事件
 * @returns {void}
 */
function onKeyDown(event) {
    if (event.key === 'Escape') {
        emit('close');
    }
}

onMounted(() => window.addEventListener('keydown', onKeyDown));
onBeforeUnmount(() => window.removeEventListener('keydown', onKeyDown));
</script>

<template>
    <Teleport to="body">
        <Transition name="fade-slide">
            <div v-if="open" class="overlay" @click.self="emit('close')">
                <div class="modal-card" @click.stop>
                    <div class="modal-header">
                        <h2 class="modal-title">{{ title }}</h2>
                        <button class="icon-button" type="button" @click="emit('close')">
                            <AppIcon name="close" />
                        </button>
                    </div>
                    <div class="modal-body">
                        <slot></slot>
                    </div>
                    <div v-if="$slots.footer" class="modal-footer">
                        <slot name="footer"></slot>
                    </div>
                </div>
            </div>
        </Transition>
    </Teleport>
</template>
