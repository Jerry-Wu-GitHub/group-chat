<script setup>
/**
 * 消息列表：懒加载消息正文、滚动加载更早消息、多选与右键菜单。
 */

import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';

import MessageItem from './MessageItem.vue';
import { copyText } from '@/utils/markdown.js';
import { formatDateTime, needsTimeDivider } from '@/utils/time.js';
import { showToast } from '@/state/toast.js';

const props = defineProps({
    /** 消息 ID 列表（按时间升序） */
    messageIds: {
        type: Array,
        default: () => [],
    },
    /** 消息 ID 到消息对象的映射 */
    messages: {
        type: Map,
        required: true,
    },
    /** 成员 ID 到成员对象的映射 */
    membersById: {
        type: Object,
        default: () => ({}),
    },
    /** 当前成员 ID */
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
    /** 是否正在加载首屏消息 */
    loadingInitial: {
        type: Boolean,
        default: false,
    },
    /** 是否正在加载更早的消息 */
    loadingOlder: {
        type: Boolean,
        default: false,
    },
});

const emit = defineEmits(['need', 'open-member', 'load-older', 'recall', 'at-bottom-change']);

const listRef = ref(null);
const contextMenu = ref(null);
const selectionMode = ref(false);
const selectedIds = ref([]);
const atBottom = ref(true);

let lastLoadRequestAt = 0;
let sizeObserver = null;
let contentObserver = null;
let contentTimer = null;
let followBottom = true;
let lastContentMutationAt = 0;
let touchStartY = 0;

/**
 * 组装带时间分隔的消息行。
 */
const rows = computed(() => {
    const result = [];
    let previousTimestamp = 0;
    for (let index = 0; index < props.messageIds.length; index += 1) {
        const messageId = props.messageIds[index];
        const message = props.messages.get(messageId) || null;
        if (
            index > 0
            && previousTimestamp
            && message?.create_at
            && needsTimeDivider(previousTimestamp, message.create_at)
        ) {
            result.push({
                key: `divider-${messageId}`,
                divider: message.create_at,
            });
        }
        result.push({
            key: messageId,
            messageId,
            message,
        });
        if (message?.create_at) {
            previousTimestamp = message.create_at;
        }
    }
    return result;
});

const contextMenuStyle = computed(() => {
    if (!contextMenu.value) return {};
    return {
        left: `${contextMenu.value.x}px`,
        top: `${contextMenu.value.y}px`,
    };
});

const selectedCount = computed(() => selectedIds.value.length);

/**
 * 重新计算是否处于底部，并在变化时通知父组件。
 *
 * @returns {void}
 */
function updateAtBottom() {
    const scroller = listRef.value;
    if (!scroller) return;
    const distance = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight;
    const nextValue = distance < 40;
    if (nextValue !== atBottom.value) {
        atBottom.value = nextValue;
        emit('at-bottom-change', nextValue);
    }
}

/**
 * 滚动到底部。
 *
 * @returns {void}
 */
function scrollToBottom() {
    const scroller = listRef.value;
    if (!scroller) return;
    followBottom = true;
    scroller.scrollTop = scroller.scrollHeight;
    nextTick(updateAtBottom);
}

/**
 * 滚动到指定消息。
 *
 * @param {string} messageId 消息 ID
 * @returns {Promise<void>}
 */
async function scrollToMessage(messageId) {
    await nextTick();
    const scroller = listRef.value;
    if (!scroller) return;
    const row = scroller.querySelector(`[data-msg-id="${messageId}"]`);
    if (!row) {
        scrollToBottom();
        return;
    }
    row.scrollIntoView({ block: 'center', behavior: 'auto' });
    row.classList.add('meta-open');
    window.setTimeout(() => row.classList.remove('meta-open'), 1500);
    followBottom = false;
    nextTick(updateAtBottom);
}

/**
 * 监听列表滚动，接近顶部时请求更早的消息。
 *
 * @returns {void}
 */
function onScroll() {
    updateAtBottom();
    if (atBottom.value) {
        followBottom = true;
    } else if (Date.now() - lastContentMutationAt > 300) {
        followBottom = false;
    }
    if (props.loadingOlder) return;
    const scroller = listRef.value;
    if (!scroller) return;
    if (scroller.scrollTop > 140) return;
    const now = Date.now();
    if (now - lastLoadRequestAt < 500) return;
    lastLoadRequestAt = now;
    emit('load-older');
}

/**
 * 鼠标滚轮向上滚动时立即停止跟随底部。
 *
 * @param {WheelEvent} event 滚轮事件
 * @returns {void}
 */
function onWheel(event) {
    if (event.deltaY < 0) {
        followBottom = false;
    } else if (atBottom.value) {
        followBottom = true;
    }
}

/**
 * 记录触摸起点。
 *
 * @param {TouchEvent} event 触摸事件
 * @returns {void}
 */
function onTouchStart(event) {
    touchStartY = event.touches[0]?.clientY || 0;
}

/**
 * 手指下滑（内容向上滚动）时停止跟随底部。
 *
 * @param {TouchEvent} event 触摸事件
 * @returns {void}
 */
function onTouchMove(event) {
    const currentY = event.touches[0]?.clientY || 0;
    if (currentY > touchStartY + 4) {
        followBottom = false;
    }
    touchStartY = currentY;
}

watch(
    () => props.messageIds,
    async (nextIds, previousIds) => {
        const scroller = listRef.value;
        if (!scroller) return;

        const wasNearBottom = (
            scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 160
        );
        const previousFirst = previousIds?.[0];
        const prepended = Boolean(
            previousIds?.length
            && nextIds.length > previousIds.length
            && nextIds[0] !== previousFirst
            && nextIds.includes(previousFirst),
        );
        const heightBefore = scroller.scrollHeight;
        const scrollTopBefore = scroller.scrollTop;

        await nextTick();

        if (prepended) {
            scroller.scrollTop = scrollTopBefore + (scroller.scrollHeight - heightBefore);
        } else if (!previousIds?.length || wasNearBottom) {
            scrollToBottom();
        }
        nextTick(updateAtBottom);
    },
);

/**
 * 打开右键菜单。
 *
 * @param {MouseEvent} event 鼠标事件
 * @param {object} message 消息
 * @returns {void}
 */
function openContextMenu(event, message) {
    const width = 150;
    const height = 128;
    contextMenu.value = {
        x: Math.min(event.clientX, window.innerWidth - width - 10),
        y: Math.min(event.clientY, window.innerHeight - height - 10),
        message,
    };
    event.stopPropagation();
}

/**
 * 关闭右键菜单。
 *
 * @returns {void}
 */
function closeContextMenu() {
    contextMenu.value = null;
}

/**
 * 复制当前右键菜单指向的消息。
 *
 * @returns {Promise<void>}
 */
async function copyContextMessage() {
    if (!contextMenu.value) return;
    await copyText(contextMenu.value.message.text);
    closeContextMenu();
    showToast('已复制消息。', 'success', 1400);
}

/**
 * 进入多选模式并选中当前消息。
 *
 * @returns {void}
 */
function startSelection() {
    if (!contextMenu.value) return;
    const messageId = contextMenu.value.message.id;
    selectionMode.value = true;
    selectedIds.value = [messageId];
    closeContextMenu();
}

/**
 * 切换某条消息的选中状态。
 *
 * @param {string} messageId 消息 ID
 * @returns {void}
 */
function toggleSelect(messageId) {
    const index = selectedIds.value.indexOf(messageId);
    if (index >= 0) {
        selectedIds.value.splice(index, 1);
    } else {
        selectedIds.value.push(messageId);
    }
}

/**
 * 复制全部选中的消息。
 *
 * @returns {Promise<void>}
 */
async function copySelected() {
    const parts = [];
    for (const messageId of props.messageIds) {
        if (!selectedIds.value.includes(messageId)) continue;
        const message = props.messages.get(messageId);
        if (message && !message.unavailable) {
            parts.push(message.text);
        }
    }
    if (parts.length === 0) {
        showToast('没有可复制的内容。', 'error', 1400);
        return;
    }
    await copyText(parts.join('\n\n'));
    showToast(`已复制 ${parts.length} 条消息。`, 'success', 1600);
}

/**
 * 退出多选模式。
 *
 * @returns {void}
 */
function exitSelection() {
    selectionMode.value = false;
    selectedIds.value = [];
}

/**
 * 撤回右键菜单指向的消息。
 *
 * @returns {void}
 */
function recallContextMessage() {
    if (!contextMenu.value) return;
    const message = contextMenu.value.message;
    closeContextMenu();
    emit('recall', message);
}

/**
 * 键盘 Esc 关闭右键菜单 / 退出多选。
 *
 * @param {KeyboardEvent} event 键盘事件
 * @returns {void}
 */
function onKeyDown(event) {
    if (event.key !== 'Escape') return;
    if (contextMenu.value) {
        closeContextMenu();
    } else if (selectionMode.value) {
        exitSelection();
    }
}

/**
 * 列表内容高度变化后重新判定是否在底部。
 * 若仍处于跟随底部状态，则继续贴底，避免懒渲染展开后内容被截断。
 *
 * @param {MutationRecord[]} records 变更记录
 * @returns {void}
 */
function onContentMutation(records) {
    const relevant = records.some((record) => {
        if (record.type === 'attributes') return true;
        const node = record.target;
        const element = node instanceof Element ? node : node.parentElement;
        if (!element) return false;
        if (element === listRef.value) return true;
        if (element.closest('.message-meta, .code-block-header, .mermaid-header')) {
            return false;
        }
        return Boolean(
            element.closest('.message-row')
            || element.closest('.md-block')
            || element.closest('.md-body'),
        );
    });
    if (!relevant) return;

    lastContentMutationAt = Date.now();
    if (contentTimer !== null) return;
    contentTimer = window.setTimeout(() => {
        contentTimer = null;
        if (followBottom) {
            scrollToBottom();
        } else {
            updateAtBottom();
        }
    }, 80);
}

/**
 * 列表可视高度变化时保持贴底或更新按钮状态。
 *
 * @returns {void}
 */
function onLayoutResize() {
    if (followBottom) {
        scrollToBottom();
    } else {
        updateAtBottom();
    }
}

onMounted(() => {
    document.addEventListener('click', closeContextMenu);
    document.addEventListener('scroll', closeContextMenu, true);
    window.addEventListener('keydown', onKeyDown);
    if (typeof ResizeObserver === 'function' && listRef.value) {
        sizeObserver = new ResizeObserver(onLayoutResize);
        sizeObserver.observe(listRef.value);
    }
    if (typeof MutationObserver === 'function' && listRef.value) {
        contentObserver = new MutationObserver(onContentMutation);
        contentObserver.observe(listRef.value, {
            childList: true,
            subtree: true,
            characterData: true,
            attributes: true,
            attributeFilter: ['data-view'],
        });
    }
    nextTick(updateAtBottom);
});

onBeforeUnmount(() => {
    document.removeEventListener('click', closeContextMenu);
    document.removeEventListener('scroll', closeContextMenu, true);
    window.removeEventListener('keydown', onKeyDown);
    if (contentTimer !== null) {
        window.clearTimeout(contentTimer);
        contentTimer = null;
    }
    sizeObserver?.disconnect();
    sizeObserver = null;
    contentObserver?.disconnect();
    contentObserver = null;
});

defineExpose({
    scrollToBottom,
    scrollToMessage,
    getScroller: () => listRef.value,
});
</script>

<template>
    <div
        id="message-list"
        ref="listRef"
        class="message-list"
        @scroll="onScroll"
        @wheel="onWheel"
        @touchstart="onTouchStart"
        @touchmove.passive="onTouchMove"
    >
        <div v-if="loadingOlder" class="load-older-indicator">正在加载更早的消息…</div>

        <template v-for="row in rows" :key="row.key">
            <div v-if="row.divider" class="time-divider">
                {{ formatDateTime(row.divider) }}
            </div>
            <MessageItem
                v-else
                :message-id="row.messageId"
                :message="row.message"
                :members-by-id="membersById"
                :current-member-id="currentMemberId"
                :markdown-enabled="markdownEnabled"
                :allow-html="allowHtml"
                :allow-scripts="allowScripts"
                :selection-mode="selectionMode"
                :selected="selectedIds.includes(row.messageId)"
                @need="emit('need', $event)"
                @open-member="(member, event) => emit('open-member', member, event)"
                @contextmenu="openContextMenu"
                @toggle-select="toggleSelect"
            />
        </template>

        <div v-if="loadingInitial" class="empty-hint" style="padding: 24px;">
            <span style="font-size: 0.82em;">正在加载消息…</span>
        </div>
        <div v-else-if="messageIds.length === 0" class="empty-hint" style="padding: 40px 24px;">
            <strong>还没有消息</strong>
            <span style="font-size: 0.8em;">发送第一条消息，开始这段匿名对话。</span>
        </div>
    </div>

    <Teleport to="body">
        <div
            v-if="contextMenu"
            class="context-menu"
            :style="contextMenuStyle"
            @click.stop
        >
            <button type="button" @click="copyContextMessage">复制</button>
            <button type="button" @click="startSelection">多选</button>
            <button
                v-if="contextMenu.message.sender_id === currentMemberId"
                class="danger"
                type="button"
                @click="recallContextMessage"
            >
                撤回
            </button>
        </div>
    </Teleport>

    <Teleport to="body">
        <div v-if="selectionMode" class="selection-toolbar" @click.stop>
            <span class="selection-count">已选 {{ selectedCount }} 条</span>
            <button class="primary-button" type="button" @click="copySelected">复制</button>
            <button class="ghost-button" type="button" @click="exitSelection">完成</button>
        </div>
    </Teleport>
</template>
