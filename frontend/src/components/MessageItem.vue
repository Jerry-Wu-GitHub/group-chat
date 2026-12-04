<script setup>
/**
 * 单条消息行：头像、昵称、气泡、悬停操作与懒加载占位。
 */

import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';

import Avatar from './Avatar.vue';
import MessageContent from './MessageContent.vue';
import { copyText } from '@/utils/markdown.js';
import { formatClock } from '@/utils/time.js';
import { showToast } from '@/state/toast.js';

const SYSTEM_MEMBER_ID = '00000000-0000-0000-0000-000000000000';

const props = defineProps({
    /** 消息 ID */
    messageId: {
        type: String,
        required: true,
    },
    /** 消息对象；尚未加载时为 null / undefined */
    message: {
        type: Object,
        default: null,
    },
    /** 成员 ID 到成员对象的映射 */
    membersById: {
        type: Object,
        default: () => ({}),
    },
    /** 当前用户的成员 ID */
    currentMemberId: {
        type: String,
        default: '',
    },
    /** 是否渲染 Markdown */
    markdownEnabled: {
        type: Boolean,
        default: true,
    },
    /** 是否允许 HTML */
    allowHtml: {
        type: Boolean,
        default: false,
    },
    /** 是否允许 HTML 中的脚本 */
    allowScripts: {
        type: Boolean,
        default: false,
    },
    /** 是否处于多选模式 */
    selectionMode: {
        type: Boolean,
        default: false,
    },
    /** 是否被选中 */
    selected: {
        type: Boolean,
        default: false,
    },
});

const emit = defineEmits(['need', 'open-member', 'contextmenu', 'toggle-select']);

const rowRef = ref(null);
let observer = null;
let requested = false;

const isSystem = computed(() => props.message?.sender_id === SYSTEM_MEMBER_ID);
const isSelf = computed(() => props.message?.sender_id === props.currentMemberId);
const isUnavailable = computed(() => Boolean(props.message?.unavailable));

const sender = computed(() => {
    if (!props.message) return null;
    return props.membersById[props.message.sender_id] || null;
});

const senderName = computed(() => {
    if (isSystem.value) return '系统';
    return sender.value?.name || 'Deactivated';
});

const avatarId = computed(() => props.message?.sender_id || props.messageId);

/**
 * 请求加载消息正文。
 *
 * @returns {void}
 */
function requestMessage() {
    if (props.message || requested) return;
    requested = true;
    emit('need', props.messageId);
}

onMounted(() => {
    if (props.message) return;
    const element = rowRef.value;
    if (!element) return;
    observer = new IntersectionObserver((entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
            requestMessage();
            observer?.disconnect();
            observer = null;
        }
    }, { rootMargin: '900px 0px', threshold: 0 });
    observer.observe(element);
});

onBeforeUnmount(() => {
    observer?.disconnect();
    observer = null;
});

watch(() => props.message, (value) => {
    if (value) {
        observer?.disconnect();
        observer = null;
    }
});

/**
 * 点击头像查看成员卡片。
 *
 * @param {MouseEvent} event 点击事件
 * @returns {void}
 */
function onAvatarClick(event) {
    if (!sender.value) return;
    emit('open-member', sender.value, event);
}

/**
 * 点击消息（多选模式下切换选中）。
 *
 * @returns {void}
 */
function onRowClick() {
    if (!props.selectionMode || !props.message || isUnavailable.value) return;
    emit('toggle-select', props.messageId);
}

/**
 * 右键菜单。
 *
 * @param {MouseEvent} event 鼠标事件
 * @returns {void}
 */
function onContextMenu(event) {
    if (!props.message || isUnavailable.value) return;
    emit('contextmenu', event, props.message);
}

/**
 * 复制消息文本。
 *
 * @param {MouseEvent} event 点击事件
 * @returns {Promise<void>}
 */
async function copyMessage(event) {
    event.stopPropagation();
    if (!props.message) return;
    await copyText(props.message.text);
    showToast('已复制消息。', 'success', 1400);
}
</script>

<template>
    <div
        ref="rowRef"
        class="message-row"
        :data-msg-id="messageId"
        :class="{
            self: isSelf && !isSystem,
            system: isSystem || isUnavailable,
            selected: props.selected,
        }"
        @click="onRowClick"
        @contextmenu.prevent="onContextMenu"
    >
        <template v-if="!isSystem && !isUnavailable">
            <Avatar
                :member-id="avatarId"
                :name="senderName"
                :size="34"
                class="message-avatar"
                @click.stop="onAvatarClick"
            />
        </template>

        <div class="message-body-wrap">
            <div
                v-if="!isSystem && !isSelf && !isUnavailable"
                class="message-sender"
            >
                {{ senderName }}
            </div>

            <div class="message-bubble" :class="{ selected: props.selected }">
                <div v-if="!props.message" class="message-placeholder">
                    <span class="dot"></span><span class="dot"></span><span class="dot"></span>
                </div>
                <div v-else-if="isUnavailable" class="message-unavailable">
                    {{ props.message.reason || '消息不可见' }}
                </div>
                <MessageContent
                    v-else
                    :text="props.message.text"
                    :message-id="props.messageId"
                    :markdown-enabled="props.markdownEnabled"
                    :allow-html="props.allowHtml"
                    :allow-scripts="props.allowScripts"
                />
            </div>

            <div v-if="props.message && !isUnavailable" class="message-meta">
                <button class="message-copy-button" type="button" @click="copyMessage">复制</button>
                <span>{{ formatClock(props.message.create_at) }}</span>
            </div>
        </div>
    </div>
</template>
