<script setup>
/**
 * 消息输入区：接收者复选、发送快捷键切换与自动增高输入框。
 */

import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';

import AppIcon from './AppIcon.vue';
import { state } from '@/state/appState.js';

const props = defineProps({
    /** 群成员列表 */
    members: {
        type: Array,
        default: () => [],
    },
    /** 当前成员 ID */
    currentMemberId: {
        type: String,
        default: '',
    },
    /** 是否正在发送 */
    sending: {
        type: Boolean,
        default: false,
    },
});

const emit = defineEmits(['send']);

const text = ref('');
const selectedIds = ref([]);
const recipientOpen = ref(false);
const shortcutOpen = ref(false);
const textareaRef = ref(null);
const initialized = ref(false);

const recipientsLabel = computed(() => {
    if (props.members.length === 0) return '所有人';
    if (selectedIds.value.length === props.members.length) return '所有人';
    if (selectedIds.value.length === 0) return '仅自己可见';
    const names = props.members
        .filter((member) => selectedIds.value.includes(member.id))
        .map((member) => member.name);
    if (names.length <= 2) return names.join('、');
    return `${names.slice(0, 2).join('、')} 等 ${names.length} 人`;
});

const canSend = computed(() => {
    return !props.sending && text.value.trim().length > 0 && props.members.length > 0;
});

/**
 * 同步成员变化后的接收者选择。
 *
 * 首次加载时默认全选；之后若原本是全选，则自动包含新成员。
 */
watch(
    () => props.members.map((member) => member.id),
    (ids, previousIds = []) => {
        if (ids.length === 0) {
            selectedIds.value = [];
            initialized.value = false;
            return;
        }
        if (!initialized.value) {
            selectedIds.value = [...ids];
            initialized.value = true;
            return;
        }
        const previousAll = previousIds.length > 0
            && previousIds.every((id) => selectedIds.value.includes(id));
        selectedIds.value = selectedIds.value.filter((id) => ids.includes(id));
        if (previousAll) {
            selectedIds.value = [...new Set([...selectedIds.value, ...ids])];
        }
    },
    { immediate: true },
);

/**
 * 切换某个接收者。
 *
 * @param {string} memberId 成员 ID
 * @returns {void}
 */
function toggleRecipient(memberId) {
    const index = selectedIds.value.indexOf(memberId);
    if (index >= 0) {
        selectedIds.value.splice(index, 1);
    } else {
        selectedIds.value.push(memberId);
    }
}

/**
 * 全选接收者。
 *
 * @returns {void}
 */
function selectAllRecipients() {
    selectedIds.value = props.members.map((member) => member.id);
}

/**
 * 清空接收者选择（仅自己可见）。
 *
 * @returns {void}
 */
function selectNoRecipients() {
    selectedIds.value = [];
}

/**
 * 发送消息。
 *
 * @returns {void}
 */
function send() {
    if (!canSend.value) return;
    const allSelected = selectedIds.value.length === props.members.length;
    emit('send', {
        targetIds: allSelected ? null : [...selectedIds.value],
        text: text.value,
    });
}

/**
 * 处理键盘发送快捷键。
 *
 * @param {KeyboardEvent} event 键盘事件
 * @returns {void}
 */
function onKeyDown(event) {
    if (event.key !== 'Enter') return;
    if (event.isComposing || event.keyCode === 229) return;
    const sendOnEnter = state.preferences.sendShortcut === 'enter';
    const withCtrl = event.ctrlKey || event.metaKey;

    if (withCtrl) {
        if (!sendOnEnter) {
            event.preventDefault();
            send();
        }
        return;
    }

    if (sendOnEnter && !event.shiftKey) {
        event.preventDefault();
        send();
    }
}

/**
 * 选择发送快捷键方案。
 *
 * @param {'enter'|'ctrl-enter'} shortcut 方案
 * @returns {void}
 */
function chooseShortcut(shortcut) {
    state.preferences.sendShortcut = shortcut;
    shortcutOpen.value = false;
}

/**
 * 清空输入框。
 *
 * @returns {void}
 */
function clearText() {
    text.value = '';
    nextTick(() => textareaRef.value?.focus());
}

/**
 * 聚焦输入框。
 *
 * @returns {void}
 */
function focus() {
    textareaRef.value?.focus();
}

/**
 * 点击其他区域时关闭下拉层。
 *
 * @param {MouseEvent} event 点击事件
 * @returns {void}
 */
function onDocumentClick(event) {
    const target = event.target;
    if (!(target instanceof Element)) return;
    if (!target.closest('.recipient-select')) {
        recipientOpen.value = false;
    }
    if (!target.closest('.shortcut-wrap')) {
        shortcutOpen.value = false;
    }
}

onMounted(() => document.addEventListener('click', onDocumentClick));
onBeforeUnmount(() => document.removeEventListener('click', onDocumentClick));

defineExpose({ clearText, focus });
</script>

<template>
    <div class="composer">
        <div class="composer-card">
            <div class="composer-toolbar">
                <div class="recipient-select" @click.stop>
                    <button
                        class="recipient-trigger"
                        type="button"
                        @click="recipientOpen = !recipientOpen"
                    >
                        <AppIcon name="users" :size="13" />
                        <span>{{ recipientsLabel }}</span>
                        <AppIcon name="chevron-up" :size="12" />
                    </button>

                    <div v-if="recipientOpen" class="recipient-menu">
                        <div class="recipient-menu-head">
                            <span>选择接收者</span>
                            <div style="display: flex; gap: 8px;">
                                <button type="button" @click="selectAllRecipients">全选</button>
                                <button type="button" @click="selectNoRecipients">全不选</button>
                            </div>
                        </div>
                        <div class="recipient-list">
                            <label
                                v-for="member in members"
                                :key="member.id"
                                class="recipient-option"
                            >
                                <input
                                    type="checkbox"
                                    :checked="selectedIds.includes(member.id)"
                                    @change="toggleRecipient(member.id)"
                                />
                                <span>{{ member.name }}</span>
                                <span
                                    v-if="member.id === currentMemberId"
                                    style="margin-left: auto; font-size: 0.72em; color: var(--text-muted);"
                                >
                                    我
                                </span>
                            </label>
                            <div v-if="members.length === 0" class="field-hint" style="padding: 10px;">
                                暂无成员
                            </div>
                        </div>
                    </div>
                </div>

                <span class="field-hint" style="font-size: 0.7em;">
                    {{
                        selectedIds.length === members.length && members.length > 0
                            ? '所有人都能看到这条消息'
                            : (selectedIds.length === 0 ? '只有自己能看到这条消息' : '仅选中的成员能看到')
                    }}
                </span>
            </div>

            <textarea
                ref="textareaRef"
                v-model="text"
                class="composer-textarea"
                rows="1"
                :placeholder="`发送消息…（${state.preferences.sendShortcut === 'enter' ? 'Enter 发送，Shift+Enter 换行' : 'Ctrl+Enter 发送，Enter 换行'}）`"
                @keydown="onKeyDown"
            ></textarea>

            <div class="composer-footer">
                <button class="send-button" type="button" :disabled="!canSend" @click="send">
                    <AppIcon name="send" :size="15" />
                    {{ sending ? '发送中…' : '发送' }}
                </button>

                <div class="shortcut-wrap" @click.stop>
                    <button
                        class="icon-button"
                        type="button"
                        title="发送快捷键"
                        style="width: 30px; height: 30px;"
                        @click="shortcutOpen = !shortcutOpen"
                    >
                        <AppIcon name="chevron-up" :size="14" />
                    </button>
                    <div v-if="shortcutOpen" class="shortcut-menu">
                        <button
                            class="shortcut-option"
                            :class="{ active: state.preferences.sendShortcut === 'enter' }"
                            type="button"
                            @click="chooseShortcut('enter')"
                        >
                            Enter 发送，Shift+Enter 换行
                        </button>
                        <button
                            class="shortcut-option"
                            :class="{ active: state.preferences.sendShortcut === 'ctrl-enter' }"
                            type="button"
                            @click="chooseShortcut('ctrl-enter')"
                        >
                            Ctrl+Enter 发送，Enter 换行
                        </button>
                    </div>
                </div>
            </div>
        </div>
    </div>
</template>
