<script setup>
/**
 * 左侧栏：群组搜索、群组列表与设置入口。
 */

import { ref, watch } from 'vue';

import AppIcon from './AppIcon.vue';
import Avatar from './Avatar.vue';
import { getGroup, joinGroup } from '@/utils/api.js';
import {
    findLocalGroup,
    sortedGroups,
    state,
    upsertLocalGroup,
} from '@/state/appState.js';
import { showToast } from '@/state/toast.js';

const props = defineProps({
    /** 当前选中的群组 ID */
    activeGroupId: {
        type: String,
        default: '',
    },
    /** 移动端侧边栏是否展开 */
    mobileOpen: {
        type: Boolean,
        default: false,
    },
});

const emit = defineEmits(['select', 'create', 'settings', 'joined', 'close']);

const searchText = ref('');
const searchState = ref(null);
let searchTimer = null;
let searchSequence = 0;

/**
 * 执行群组搜索。
 *
 * @returns {Promise<void>}
 */
async function runSearch() {
    const groupId = searchText.value.trim();
    if (!groupId) {
        searchState.value = null;
        return;
    }

    searchSequence += 1;
    const currentSequence = searchSequence;
    const localGroup = findLocalGroup(groupId);
    searchState.value = { loading: true, groupId };

    try {
        const response = await getGroup(groupId, localGroup?.token || '');
        if (currentSequence !== searchSequence) return;
        searchState.value = {
            loading: false,
            groupId,
            group: response?.data || null,
            joined: Boolean(localGroup),
        };
    } catch (error) {
        if (currentSequence !== searchSequence) return;
        searchState.value = {
            loading: false,
            groupId,
            error: error.status === 404 ? '未找到该群组。' : error.message,
        };
    }
}

watch(searchText, () => {
    window.clearTimeout(searchTimer);
    const value = searchText.value.trim();
    if (!value) {
        searchSequence += 1;
        searchState.value = null;
        return;
    }
    searchTimer = window.setTimeout(runSearch, 420);
});

/**
 * 按下回车立刻搜索。
 *
 * @param {KeyboardEvent} event 键盘事件
 * @returns {void}
 */
function onSearchEnter(event) {
    if (event.key !== 'Enter' || event.isComposing) return;
    window.clearTimeout(searchTimer);
    runSearch();
}

/**
 * 搜索框失去焦点后隐藏搜索结果。
 * 使用延时检查，避免点击结果中的按钮时被误隐藏。
 *
 * @returns {void}
 */
function onSearchBlur() {
    window.setTimeout(() => {
        const activeElement = document.activeElement;
        if (
            activeElement instanceof Element
            && activeElement.closest('.search-result')
        ) {
            return;
        }
        searchSequence += 1;
        searchState.value = null;
    }, 0);
}

/**
 * 选中一个本地群组。
 *
 * @param {string} groupId 群组 ID
 * @returns {void}
 */
function selectGroup(groupId) {
    emit('select', groupId);
    emit('close');
}

/**
 * 加入搜索到的群组。
 *
 * @returns {Promise<void>}
 */
async function joinSearchedGroup() {
    const current = searchState.value;
    if (!current?.groupId) return;
    searchState.value = { ...current, joining: true };

    try {
        const nickname = state.preferences.defaultNickname.trim();
        const memberResponse = await joinGroup(current.groupId, nickname);
        const member = memberResponse.data;
        let title = current.group?.title || '群聊';
        try {
            const detail = await getGroup(current.groupId, member.token);
            title = detail?.data?.title || title;
        } catch {
            // 标题获取失败时使用已有信息即可。
        }

        const now = Date.now() / 1000;
        upsertLocalGroup({
            groupId: current.groupId,
            title,
            memberId: member.id,
            token: member.token,
            lastFetchedAt: now,
            latestMessageAt: 0,
            unread: 0,
            joinedAt: now,
        });
        searchText.value = '';
        searchState.value = null;
        showToast('已加入群组。', 'success');
        emit('joined', current.groupId);
        emit('close');
    } catch (error) {
        searchState.value = { ...current, joining: false };
        showToast(error.message, 'error');
    }
}

/**
 * 打开已加入的群组。
 *
 * @returns {void}
 */
function openSearchedGroup() {
    const current = searchState.value;
    if (!current?.groupId) return;
    selectGroup(current.groupId);
    searchText.value = '';
}
</script>

<template>
    <aside class="sidebar" :class="{ open: mobileOpen }">
        <div class="sidebar-top">
            <div class="search-wrap">
                <span class="search-icon"><AppIcon name="search" :size="15" /></span>
                <input
                    v-model="searchText"
                    class="search-input"
                    type="text"
                    placeholder="输入群 ID 搜索"
                    spellcheck="false"
                    @keydown="onSearchEnter"
                    @blur="onSearchBlur"
                />
            </div>
            <button
                class="add-group-button"
                type="button"
                title="新建群组"
                @click="emit('create')"
            >
                <AppIcon name="plus" :size="19" />
            </button>
        </div>

        <div v-if="searchState" class="search-result" :class="{ error: searchState.error }">
            <template v-if="searchState.loading">
                正在搜索…
            </template>
            <template v-else-if="searchState.error">
                {{ searchState.error }}
            </template>
            <template v-else>
                <div class="search-result-title">
                    {{ searchState.group?.title || '该群组未公开群名' }}
                </div>
                <div class="search-result-meta">
                    ID：{{ searchState.groupId }}
                    <template v-if="searchState.group?.member_count !== undefined">
                        <br />成员数：{{ searchState.group.member_count }}
                    </template>
                </div>
                <div class="search-result-actions">
                    <button
                        v-if="searchState.joined"
                        class="primary-button"
                        type="button"
                        @click="openSearchedGroup"
                    >
                        打开群组
                    </button>
                    <button
                        v-else-if="searchState.group?.allow_join"
                        class="primary-button"
                        type="button"
                        :disabled="searchState.joining"
                        @click="joinSearchedGroup"
                    >
                        {{ searchState.joining ? '加入中…' : '加入' }}
                    </button>
                    <span v-else class="field-hint">该群不允许新人加入</span>
                </div>
            </template>
        </div>

        <div class="group-list">
            <div
                v-for="group in sortedGroups"
                :key="group.groupId"
                class="group-item"
                :class="{ active: group.groupId === props.activeGroupId }"
                @click="selectGroup(group.groupId)"
            >
                <Avatar :member-id="group.groupId" :name="group.title" :size="38" />
                <div class="group-main">
                    <div class="group-title">
                        <span class="pin-icon" v-if="group.pinned"><AppIcon name="pin" :size="12" /></span>
                        <span>{{ group.title }}</span>
                    </div>
                    <div class="group-subtitle">{{ group.remark || group.groupId }}</div>
                </div>
                <span v-if="group.unread > 0" class="unread-badge">
                    {{ group.unread > 99 ? '99+' : group.unread }}
                </span>
            </div>

            <div v-if="sortedGroups.length === 0" class="empty-hint" style="height: 180px; gap: 8px;">
                <AppIcon name="message" :size="30" />
                <span style="font-size: 0.82em;">还没有加入任何群组</span>
                <span style="font-size: 0.72em;">搜索群 ID 或点击 + 新建</span>
            </div>
        </div>

        <div class="sidebar-footer">
            <button
                class="icon-button sidebar-settings-button"
                type="button"
                title="设置"
                aria-label="设置"
                @click="emit('settings')"
            >
                <AppIcon name="settings" :size="17" />
            </button>
        </div>
    </aside>
</template>
