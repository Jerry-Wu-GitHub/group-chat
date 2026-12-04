<script setup>
/**
 * 右侧聊天视图：群信息、消息流、输入区以及群设置 / 历史记录 / 成员卡片。
 */

import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';

import AppIcon from './AppIcon.vue';
import Composer from './Composer.vue';
import GroupSettingsPanel from './GroupSettingsPanel.vue';
import HistoryPanel from './HistoryPanel.vue';
import MemberCard from './MemberCard.vue';
import MessageList from './MessageList.vue';
import SplitResizer from './SplitResizer.vue';
import {
    getGroup,
    listMembers,
    leaveMember,
    recallMessage,
    sendMessage,
    updateGroup,
} from '@/utils/api.js';
import { copyText } from '@/utils/markdown.js';
import { useMessageFeed } from '@/composables/useMessageFeed.js';
import {
    removeLocalGroup,
    state,
    updateLocalGroup,
} from '@/state/appState.js';
import { showToast } from '@/state/toast.js';

const props = defineProps({
    /** 本地群组记录 */
    group: {
        type: Object,
        default: null,
    },
});

const emit = defineEmits(['toggle-sidebar']);

const groupInfo = ref(null);
const members = ref([]);
const loadingMeta = ref(false);
const sending = ref(false);
const showGroupSettings = ref(false);
const showHistory = ref(false);
const memberCard = ref(null);
const composerRef = ref(null);
const messageListRef = ref(null);
const chatBodyRef = ref(null);
const messagesAtBottom = ref(true);

let pollTimer = null;
let pollBusy = false;
let lastErrorToastAt = 0;
let pollCount = 0;

const membersById = computed(() => {
    const map = {};
    for (const member of members.value) {
        map[member.id] = member;
    }
    return map;
});

const currentMemberId = computed(() => props.group?.memberId || '');
const canManage = computed(() => {
    return Boolean(groupInfo.value && groupInfo.value.owner_id === currentMemberId.value);
});

/**
 * 显示限频的错误提示。
 *
 * @param {Error} error 错误
 * @returns {void}
 */
function reportError(error) {
    console.warn('聊天视图请求失败:', error);
    const now = Date.now();
    if (now - lastErrorToastAt < 8000) return;
    lastErrorToastAt = now;
    showToast(error.message || '请求失败。', 'error');
}

/**
 * 处理群组失效（已解散、被移出、令牌无效）。
 *
 * @param {string} message 提示文案
 * @returns {void}
 */
function handleGroupLost(message) {
    if (!props.group) return;
    removeLocalGroup(props.group.groupId);
    showToast(message, 'error', 3200);
}

const feed = useMessageFeed({
    getGroupId: () => props.group?.groupId || '',
    getToken: () => props.group?.token || '',
    onMessageSeen: (message) => {
        if (!props.group || !message?.create_at) return;
        const latest = Math.max(props.group.latestMessageAt || 0, message.create_at);
        updateLocalGroup(props.group.groupId, {
            latestMessageAt: latest,
            lastFetchedAt: Date.now() / 1000,
            unread: 0,
        });
    },
    onNewMessages: () => {
        if (!props.group) return;
        updateLocalGroup(props.group.groupId, {
            latestMessageAt: Math.max(
                props.group.latestMessageAt || 0,
                Date.now() / 1000,
            ),
            lastFetchedAt: Date.now() / 1000,
            unread: 0,
        });
    },
    onError: reportError,
});

/**
 * 加载群内全部成员（自动翻页）。
 *
 * @returns {Promise<void>}
 */
async function loadAllMembers() {
    if (!props.group) return;
    const collected = [];
    let page = 1;
    while (page <= 50) {
        const response = await listMembers(
            props.group.groupId,
            props.group.token,
            page,
            100,
        );
        const pageItems = Array.isArray(response?.data) ? response.data : [];
        for (const item of pageItems) {
            collected.push({ id: item[0], name: item[1] });
        }
        const total = Number(response?.meta?.total) || 0;
        if (collected.length >= total || pageItems.length === 0) break;
        page += 1;
    }
    members.value = collected;
}

/**
 * 刷新群信息与成员。
 *
 * @param {boolean} [silent] 是否静默处理错误
 * @returns {Promise<void>}
 */
async function refreshMetadata(silent = false) {
    if (!props.group) return;
    if (!silent) loadingMeta.value = true;
    try {
        const response = await getGroup(props.group.groupId, props.group.token);
        const data = response?.data || null;
        if (!data || !data.id) {
            handleGroupLost('你已经不在该群中。');
            return;
        }
        groupInfo.value = data;
        updateLocalGroup(props.group.groupId, {
            title: data.title,
            unread: 0,
        });
        await loadAllMembers();
    } catch (error) {
        if (error.status === 404 || error.status === 403 || error.status === 401) {
            handleGroupLost(error.status === 404 ? '群组不存在或已解散。' : '你已经不在该群中。');
            return;
        }
        if (!silent) reportError(error);
    } finally {
        if (!silent) loadingMeta.value = false;
    }
}

/**
 * 加载当前群组的首屏内容。
 *
 * @returns {Promise<void>}
 */
async function openGroup() {
    groupInfo.value = null;
    members.value = [];
    memberCard.value = null;
    showGroupSettings.value = false;
    showHistory.value = false;
    messagesAtBottom.value = true;
    if (!props.group) return;

    await refreshMetadata();
    if (!props.group || !props.group.token) return;
    await feed.loadInitial();
}

watch(
    () => [props.group?.groupId, props.group?.token],
    () => {
        openGroup();
    },
    { immediate: true },
);

/**
 * 发送消息。
 *
 * @param {{targetIds: string[]|null, text: string}} payload 消息内容
 * @returns {Promise<void>}
 */
async function handleSend(payload) {
    if (!props.group || sending.value) return;
    sending.value = true;
    try {
        const response = await sendMessage(
            props.group.groupId,
            props.group.token,
            {
                target_ids: payload.targetIds,
                text: payload.text,
            },
        );
        feed.appendMessage(response.data);
        composerRef.value?.clearText();
        await nextTick();
        messageListRef.value?.scrollToBottom();
    } catch (error) {
        reportError(error);
    } finally {
        sending.value = false;
    }
}

/**
 * 撤回自己的消息。
 *
 * @param {object} message 消息
 * @returns {Promise<void>}
 */
async function handleRecall(message) {
    if (!props.group) return;
    try {
        await recallMessage(props.group.groupId, message.id, props.group.token);
        feed.removeMessage(message.id);
        showToast('消息已撤回。', 'success', 1600);
    } catch (error) {
        reportError(error);
    }
}

/**
 * 打开成员卡片。
 *
 * @param {object} member 成员
 * @param {MouseEvent} event 点击事件
 * @returns {void}
 */
function openMemberCard(member, event) {
    if (!member) return;
    const element = event.currentTarget || event.target;
    if (!element || typeof element.getBoundingClientRect !== 'function') return;
    const rect = element.getBoundingClientRect();
    const width = 214;
    let left = rect.left;
    if (left + width > window.innerWidth - 12) {
        left = window.innerWidth - width - 12;
    }
    let top = rect.bottom + 8;
    if (top + 220 > window.innerHeight) {
        top = Math.max(12, rect.top - 228);
    }
    memberCard.value = {
        member,
        position: { left: Math.max(12, left), top },
    };
}

/**
 * 转让群主。
 *
 * @param {object} member 目标成员
 * @returns {Promise<void>}
 */
async function transferOwner(member) {
    if (!props.group) return;
    if (!window.confirm(`确定把群主转让给 ${member.name} 吗？`)) return;
    try {
        const response = await updateGroup(props.group.groupId, props.group.token, {
            owner_id: member.id,
        });
        groupInfo.value = response.data;
        memberCard.value = null;
        await refreshMetadata(true);
        showToast('群主已转让。', 'success');
    } catch (error) {
        reportError(error);
    }
}

/**
 * 踢出成员。
 *
 * @param {object} member 目标成员
 * @returns {Promise<void>}
 */
async function kickMember(member) {
    if (!props.group) return;
    if (!window.confirm(`确定把 ${member.name} 踢出群组吗？`)) return;
    try {
        await leaveMember(props.group.groupId, member.id, props.group.token);
        memberCard.value = null;
        await refreshMetadata(true);
        showToast('成员已移出群组。', 'success');
    } catch (error) {
        reportError(error);
    }
}

/**
 * 复制群 ID 分享。
 *
 * @returns {Promise<void>}
 */
async function shareGroup() {
    if (!props.group) return;
    await copyText(props.group.groupId);
    showToast('群 ID 已复制到剪贴板。', 'success');
}

/**
 * 处理群信息更新。
 *
 * @param {object} data 新的群信息
 * @returns {void}
 */
function onGroupUpdated(data) {
    if (!data) return;
    groupInfo.value = data;
    if (props.group) {
        updateLocalGroup(props.group.groupId, { title: data.title });
    }
}

/**
 * 双击历史记录定位到聊天。
 *
 * @param {object} message 目标消息
 * @returns {Promise<void>}
 */
async function jumpToMessage(message) {
    showHistory.value = false;
    const targetId = await feed.loadAround(message.create_at, message.id);
    if (targetId) {
        await nextTick();
        messageListRef.value?.scrollToMessage(targetId);
    }
}

/**
 * 定时轮询新消息与群信息。
 *
 * @returns {Promise<void>}
 */
async function poll() {
    if (pollBusy || !props.group) return;
    pollBusy = true;
    pollCount += 1;
    try {
        await feed.pollNew();
        if (!showGroupSettings.value && pollCount % 3 === 0) {
            await refreshMetadata(true);
        }
        updateLocalGroup(props.group.groupId, {
            lastFetchedAt: Date.now() / 1000,
            unread: 0,
        });
    } finally {
        pollBusy = false;
    }
}

/**
 * 将输入区高度限制在当前聊天区域允许的范围内。
 *
 * @returns {void}
 */
function clampComposerHeight() {
    const body = chatBodyRef.value;
    if (!body) return;
    const maxHeight = Math.max(150, body.clientHeight - 80 - 8);
    const current = Number(state.preferences.composerHeight) || 160;
    state.preferences.composerHeight = Math.round(
        Math.min(maxHeight, Math.max(150, current)),
    );
}

/**
 * 拖动消息区与输入区之间的分隔线。
 *
 * @param {{clientY: number}} payload 指针位置
 * @returns {void}
 */
function onComposerResize(payload) {
    const body = chatBodyRef.value;
    if (!body) return;
    const rect = body.getBoundingClientRect();
    const maxHeight = Math.max(150, body.clientHeight - 80 - 8);
    const nextHeight = rect.bottom - payload.clientY;
    state.preferences.composerHeight = Math.round(
        Math.min(maxHeight, Math.max(150, nextHeight)),
    );
}

/**
 * 回到底部。
 *
 * @returns {void}
 */
function scrollToBottom() {
    messageListRef.value?.scrollToBottom();
}

let resizeObserver = null;

onMounted(() => {
    pollTimer = window.setInterval(poll, 4000);
    window.addEventListener('resize', clampComposerHeight);
    if (typeof ResizeObserver === 'function') {
        resizeObserver = new ResizeObserver(clampComposerHeight);
        if (chatBodyRef.value) resizeObserver.observe(chatBodyRef.value);
    }
    nextTick(clampComposerHeight);
});

onBeforeUnmount(() => {
    window.clearInterval(pollTimer);
    window.removeEventListener('resize', clampComposerHeight);
    resizeObserver?.disconnect();
    resizeObserver = null;
});
</script>

<template>
    <section v-if="group" class="chat-view">
        <header class="chat-header">
            <button
                class="icon-button mobile-sidebar-toggle"
                type="button"
                @click="emit('toggle-sidebar')"
            >
                <AppIcon name="menu" />
            </button>

            <div class="chat-title-wrap">
                <div class="chat-title">{{ groupInfo?.title || group.title }}</div>
                <div class="chat-subtitle">{{ members.length }} 位成员</div>
            </div>

            <div class="chat-actions">
                <button class="icon-button" type="button" title="分享群 ID" @click="shareGroup">
                    <AppIcon name="share" />
                </button>
                <button class="icon-button" type="button" title="聊天记录" @click="showHistory = true">
                    <AppIcon name="clock" />
                </button>
                <button class="icon-button" type="button" title="群设置" @click="showGroupSettings = true">
                    <AppIcon name="settings" />
                </button>
            </div>
        </header>

        <div ref="chatBodyRef" class="chat-body">
            <div class="message-area">
                <MessageList
                    ref="messageListRef"
                    :message-ids="feed.messageIds.value"
                    :messages="feed.messages"
                    :members-by-id="membersById"
                    :current-member-id="currentMemberId"
                    :markdown-enabled="state.preferences.markdownEnabled"
                    :allow-html="state.preferences.markdownEnabled && state.preferences.htmlEnabled"
                    :allow-scripts="state.preferences.markdownEnabled && state.preferences.htmlEnabled && state.preferences.scriptsEnabled"
                    :loading-initial="feed.loadingInitial.value"
                    :loading-older="feed.loadingOlder.value"
                    @need="feed.ensureMessage"
                    @load-older="feed.loadOlder"
                    @open-member="openMemberCard"
                    @recall="handleRecall"
                    @at-bottom-change="messagesAtBottom = $event"
                />
                <button
                    v-if="!messagesAtBottom"
                    class="scroll-bottom-button"
                    type="button"
                    @click="scrollToBottom"
                >
                    <AppIcon name="chevron-down" :size="13" />
                    回到底部
                </button>
            </div>

            <SplitResizer orientation="horizontal" @drag="onComposerResize" />

            <Composer
                ref="composerRef"
                :style="{ height: `${state.preferences.composerHeight}px` }"
                :members="members"
                :current-member-id="currentMemberId"
                :sending="sending"
                @send="handleSend"
            />
        </div>

        <GroupSettingsPanel
            :open="showGroupSettings"
            :group="group"
            :group-info="groupInfo"
            :members="members"
            :current-member-id="currentMemberId"
            @close="showGroupSettings = false"
            @refresh="refreshMetadata(true)"
            @group-updated="onGroupUpdated"
            @open-member="openMemberCard"
        />

        <HistoryPanel
            :open="showHistory"
            :group="group"
            :members="members"
            :current-member-id="currentMemberId"
            @close="showHistory = false"
            @jump="jumpToMessage"
        />

        <MemberCard
            v-if="memberCard"
            :member="memberCard.member"
            :position="memberCard.position"
            :can-manage="canManage"
            :current-member-id="currentMemberId"
            :owner-id="groupInfo?.owner_id || ''"
            @close="memberCard = null"
            @transfer="transferOwner"
            @kick="kickMember"
        />
    </section>
</template>
