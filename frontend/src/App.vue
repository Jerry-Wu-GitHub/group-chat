<script setup>
/**
 * 应用根组件：布局、全局初始化、未读轮询与弹窗调度。
 */

import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';

import ChatView from './components/ChatView.vue';
import CreateGroupModal from './components/CreateGroupModal.vue';
import SettingsPanel from './components/SettingsPanel.vue';
import Sidebar from './components/Sidebar.vue';
import SplitResizer from './components/SplitResizer.vue';
import ToastContainer from './components/ToastContainer.vue';
import { getGroup, getMessage, listMessageIds } from './utils/api.js';
import {
    applyPreferences,
    findLocalGroup,
    removeLocalGroup,
    setActiveGroup,
    state,
    updateLocalGroup,
    watchSystemTheme,
} from './state/appState.js';
import { showToast } from './state/toast.js';

const showSettings = ref(false);
const showCreateGroup = ref(false);
const mobileSidebarOpen = ref(false);

let refreshTimer = null;
let pollTimer = null;
let pollBusy = false;
let stopThemeWatch = null;

const activeGroup = computed(() => {
    if (!state.activeGroupId) return null;
    return findLocalGroup(state.activeGroupId);
});

const appShellStyle = computed(() => ({
    '--sidebar-width': `${state.preferences.sidebarWidth}px`,
}));

const MIN_SIDEBAR_WIDTH = 168;
const MIN_CHAT_WIDTH = 360;

/**
 * 把左侧栏宽度限制在允许范围内。
 *
 * @returns {void}
 */
function clampSidebarWidth() {
    const maxWidth = Math.max(
        MIN_SIDEBAR_WIDTH,
        window.innerWidth - MIN_CHAT_WIDTH - 8,
    );
    const current = Number(state.preferences.sidebarWidth) || 292;
    state.preferences.sidebarWidth = Math.round(
        Math.min(maxWidth, Math.max(MIN_SIDEBAR_WIDTH, current)),
    );
}

/**
 * 拖动左侧栏分隔线。
 *
 * @param {{clientX: number}} payload 指针位置
 * @returns {void}
 */
function onSidebarResize(payload) {
    const maxWidth = Math.max(
        MIN_SIDEBAR_WIDTH,
        window.innerWidth - MIN_CHAT_WIDTH - 8,
    );
    state.preferences.sidebarWidth = Math.round(
        Math.min(maxWidth, Math.max(MIN_SIDEBAR_WIDTH, payload.clientX)),
    );
}

/**
 * 读取某条消息的时间戳。
 *
 * @param {object} group 本地群组记录
 * @param {string} messageId 消息 ID
 * @returns {Promise<number>}
 */
async function fetchMessageTimestamp(group, messageId) {
    try {
        const response = await getMessage(group.groupId, messageId, group.token);
        return Number(response?.data?.create_at) || 0;
    } catch {
        return 0;
    }
}

/**
 * 刷新单个群组的标题与未读数。
 *
 * @param {object} group 本地群组记录
 * @returns {Promise<void>}
 */
async function refreshGroup(group, countUnread = true) {
    const now = Date.now() / 1000;
    try {
        const response = await getGroup(group.groupId, group.token);
        const data = response?.data || null;
        if (!data || !data.id) {
            removeLocalGroup(group.groupId);
            return;
        }
        updateLocalGroup(group.groupId, { title: data.title });

        if (state.activeGroupId === group.groupId) {
            updateLocalGroup(group.groupId, { unread: 0, lastFetchedAt: now });
            return;
        }
        if (!countUnread) return;

        const start = group.lastFetchedAt || now;
        const messageResponse = await listMessageIds(group.groupId, group.token, {
            start,
            order: 'asc',
            limit: 200,
        });
        const ids = Array.isArray(messageResponse?.data) ? messageResponse.data : [];
        const patch = {
            unread: ids.length,
            lastFetchedAt: now,
        };
        if (ids.length > 0) {
            const timestamp = await fetchMessageTimestamp(group, ids[ids.length - 1]);
            if (timestamp > (group.latestMessageAt || 0)) {
                patch.latestMessageAt = timestamp;
            }
        }
        updateLocalGroup(group.groupId, patch);
    } catch (error) {
        if (error.status === 404 || error.status === 403 || error.status === 401) {
            removeLocalGroup(group.groupId);
            return;
        }
        console.warn(`刷新群组 ${group.groupId} 失败:`, error);
    }
}

/**
 * 刷新所有已加入群组。
 *
 * @returns {Promise<void>}
 */
async function refreshAllGroups(countUnread = true) {
    const groups = [...state.groups];
    const concurrency = 4;
    for (let index = 0; index < groups.length; index += concurrency) {
        const batch = groups.slice(index, index + concurrency);
        await Promise.allSettled(
            batch.map((group) => refreshGroup(group, countUnread)),
        );
    }
}

/**
 * 轮询非当前群组的新消息。
 *
 * @param {object} group 本地群组记录
 * @returns {Promise<void>}
 */
async function pollInactiveGroup(group) {
    const now = Date.now() / 1000;
    try {
        const response = await listMessageIds(group.groupId, group.token, {
            after: group.lastFetchedAt || now,
            order: 'asc',
            limit: 100,
        });
        const ids = Array.isArray(response?.data) ? response.data : [];
        const patch = { lastFetchedAt: now };
        if (ids.length > 0) {
            patch.unread = (group.unread || 0) + ids.length;
            const timestamp = await fetchMessageTimestamp(group, ids[ids.length - 1]);
            if (timestamp > (group.latestMessageAt || 0)) {
                patch.latestMessageAt = timestamp;
            }
        }
        updateLocalGroup(group.groupId, patch);
    } catch (error) {
        if (error.status === 404 || error.status === 403 || error.status === 401) {
            removeLocalGroup(group.groupId);
        }
    }
}

/**
 * 轮询全部非当前群组。
 *
 * @returns {Promise<void>}
 */
async function pollInactiveGroups() {
    if (pollBusy) return;
    pollBusy = true;
    try {
        const groups = state.groups.filter((group) => group.groupId !== state.activeGroupId);
        await Promise.allSettled(groups.map((group) => pollInactiveGroup(group)));
    } finally {
        pollBusy = false;
    }
}

/**
 * 选择群组。
 *
 * @param {string} groupId 群组 ID
 * @returns {void}
 */
function selectGroup(groupId) {
    setActiveGroup(groupId);
    mobileSidebarOpen.value = false;
}

/**
 * 新建群组完成后打开它。
 *
 * @param {string} groupId 群组 ID
 * @returns {void}
 */
function onGroupCreated(groupId) {
    selectGroup(groupId);
}

/**
 * 加入群组完成后打开它。
 *
 * @param {string} groupId 群组 ID
 * @returns {void}
 */
function onGroupJoined(groupId) {
    selectGroup(groupId);
}

/**
 * 设置面板关闭后刷新一次数据（可能导入了新群组）。
 *
 * @returns {void}
 */
function closeSettings() {
    showSettings.value = false;
    refreshAllGroups(false);
}

watch(
    () => [
        state.preferences.theme,
        state.preferences.accentColor,
        state.preferences.fontSize,
        state.preferences.groupTitleFont,
        state.preferences.markdownFont,
        state.preferences.codeFont,
    ],
    () => applyPreferences(),
);

onMounted(() => {
    applyPreferences();
    stopThemeWatch = watchSystemTheme();
    clampSidebarWidth();
    window.addEventListener('resize', clampSidebarWidth);

    if (!state.activeGroupId && state.groups.length > 0) {
        setActiveGroup(state.groups[0].groupId);
    }

    refreshAllGroups();
    pollTimer = window.setInterval(pollInactiveGroups, 5000);
    refreshTimer = window.setInterval(() => refreshAllGroups(false), 60000);
});

onBeforeUnmount(() => {
    window.clearInterval(pollTimer);
    window.clearInterval(refreshTimer);
    window.removeEventListener('resize', clampSidebarWidth);
    stopThemeWatch?.();
});
</script>

<template>
    <div class="app-shell" :style="appShellStyle">
        <Sidebar
            :active-group-id="state.activeGroupId || ''"
            :mobile-open="mobileSidebarOpen"
            @select="selectGroup"
            @create="showCreateGroup = true"
            @settings="showSettings = true"
            @joined="onGroupJoined"
            @close="mobileSidebarOpen = false"
        />

        <SplitResizer orientation="vertical" @drag="onSidebarResize" />

        <ChatView
            v-if="activeGroup"
            :group="activeGroup"
            @toggle-sidebar="mobileSidebarOpen = !mobileSidebarOpen"
        />

        <main v-else class="chat-view">
            <div class="empty-hint">
                <span class="brand-mark" style="width: 52px; height: 52px; border-radius: 16px; font-size: 1.4em;">G</span>
                <strong>匿名、临时的群聊</strong>
                <span style="font-size: 0.82em; max-width: 360px; line-height: 1.7;">
                    从左侧搜索群 ID 加入群组，或点击 + 新建一个群组。所有身份都与群内的一次性令牌绑定。
                </span>
            </div>
        </main>

        <SettingsPanel :open="showSettings" @close="closeSettings" />
        <CreateGroupModal
            :open="showCreateGroup"
            @close="showCreateGroup = false"
            @created="onGroupCreated"
        />
        <ToastContainer />
    </div>
</template>
