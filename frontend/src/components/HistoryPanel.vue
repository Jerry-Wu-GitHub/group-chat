<script setup>
/**
 * 历史消息面板：按发送者、起止时间筛选，双击定位到聊天。
 */

import { ref, watch } from 'vue';

import BaseModal from './BaseModal.vue';
import { getMessage, listMessageIds } from '@/utils/api.js';
import {
    formatDateTime,
    fromDatetimeLocal,
} from '@/utils/time.js';

const SYSTEM_MEMBER_ID = '00000000-0000-0000-0000-000000000000';

const props = defineProps({
    /** 是否打开 */
    open: {
        type: Boolean,
        default: false,
    },
    /** 本地群组记录 */
    group: {
        type: Object,
        default: null,
    },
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
});

const emit = defineEmits(['close', 'jump']);

const senderId = ref('');
const startValue = ref('');
const endValue = ref('');
const results = ref([]);
const loading = ref(false);
const errorMessage = ref('');

/**
 * 查找发送者昵称。
 *
 * @param {object} message 消息
 * @returns {string}
 */
function senderName(message) {
    if (message.sender_id === SYSTEM_MEMBER_ID) return '系统';
    const member = props.members.find((item) => item.id === message.sender_id);
    return member?.name || 'Deactivated';
}

/**
 * 查询历史消息。
 *
 * @returns {Promise<void>}
 */
async function runSearch() {
    if (!props.group) return;
    loading.value = true;
    errorMessage.value = '';
    try {
        const start = fromDatetimeLocal(startValue.value);
        const end = fromDatetimeLocal(endValue.value);
        const response = await listMessageIds(props.group.groupId, props.group.token, {
            sender_id: senderId.value || undefined,
            start: start ?? undefined,
            end: end ?? undefined,
            order: 'asc',
            limit: 100,
        });
        const ids = Array.isArray(response?.data) ? response.data : [];

        const settled = await Promise.allSettled(
            ids.map((messageId) => getMessage(
                props.group.groupId,
                messageId,
                props.group.token,
            )),
        );
        results.value = settled
            .filter((item) => item.status === 'fulfilled')
            .map((item) => item.value?.data)
            .filter(Boolean);
    } catch (error) {
        errorMessage.value = error.message;
        results.value = [];
    } finally {
        loading.value = false;
    }
}

/**
 * 清空筛选条件。
 *
 * @returns {Promise<void>}
 */
async function resetFilters() {
    senderId.value = '';
    startValue.value = '';
    endValue.value = '';
    await runSearch();
}

/**
 * 点击时间输入框时打开原生日期时间选择器。
 *
 * @param {MouseEvent} event 点击事件
 * @returns {void}
 */
function openDatePicker(event) {
    const input = event.currentTarget;
    if (!input || typeof input.showPicker !== 'function') return;
    try {
        input.showPicker();
    } catch {
        // 浏览器不支持或当前不允许打开选择器时忽略。
    }
}

/**
 * 双击定位到聊天。
 *
 * @param {object} message 消息
 * @returns {void}
 */
function jumpToMessage(message) {
    emit('jump', message);
    emit('close');
}

watch(
    () => props.open,
    (open) => {
        if (open) {
            senderId.value = '';
            startValue.value = '';
            endValue.value = '';
            runSearch();
        }
    },
    { immediate: true },
);
</script>

<template>
    <BaseModal title="聊天记录" :open="open" @close="emit('close')">
        <div class="history-filters">
            <div class="field-row">
                <label class="field-label">发送者</label>
                <select v-model="senderId" class="select-input">
                    <option value="">全部成员</option>
                    <option v-for="member in members" :key="member.id" :value="member.id">
                        {{ member.name }}
                    </option>
                </select>
            </div>
            <div class="field-row">
                <label class="field-label">起止时间</label>
                <div class="history-time-range">
                    <input v-model="startValue" class="text-input" type="datetime-local" style="font-size: 0.78em;" @click="openDatePicker" />
                    <input v-model="endValue" class="text-input" type="datetime-local" style="font-size: 0.78em;" @click="openDatePicker" />
                </div>
            </div>
            <div class="full" style="display: flex; justify-content: flex-end; gap: 8px;">
                <button class="ghost-button" type="button" style="height: 32px; font-size: 0.78em;" @click="resetFilters">
                    重置
                </button>
                <button class="primary-button" type="button" style="height: 32px; font-size: 0.78em;" :disabled="loading" @click="runSearch">
                    {{ loading ? '查询中…' : '查询' }}
                </button>
            </div>
        </div>

        <div class="field-hint" style="margin-bottom: 8px;">
            双击某条消息可以定位到聊天。最多显示 100 条记录。
        </div>

        <div class="history-results">
            <div v-if="loading" class="history-empty">正在加载…</div>
            <div v-else-if="errorMessage" class="history-empty">{{ errorMessage }}</div>
            <div v-else-if="results.length === 0" class="history-empty">没有符合条件的消息</div>
            <template v-else>
                <div
                    v-for="message in results"
                    :key="message.id"
                    class="history-item"
                    title="双击定位到聊天"
                    @dblclick="jumpToMessage(message)"
                >
                    <div class="history-item-head">
                        <span>{{ senderName(message) }}</span>
                        <span>{{ formatDateTime(message.create_at) }}</span>
                    </div>
                    <div class="history-item-text">{{ message.text || '（空消息）' }}</div>
                </div>
            </template>
        </div>
    </BaseModal>
</template>
