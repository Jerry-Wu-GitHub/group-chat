<script setup>
/**
 * 新建群组弹窗：配置 POST /groups 参数并自动入群。
 */

import { reactive, ref, watch } from 'vue';

import AppIcon from './AppIcon.vue';
import BaseModal from './BaseModal.vue';
import { createGroup, getGroup, joinGroup } from '@/utils/api.js';
import { state, upsertLocalGroup } from '@/state/appState.js';
import { showToast } from '@/state/toast.js';

const props = defineProps({
    /** 是否打开 */
    open: {
        type: Boolean,
        default: false,
    },
});

const emit = defineEmits(['close', 'created']);

const submitting = ref(false);

const form = reactive({
    title: '',
    visitorPermissions: [],
    allowJoin: true,
    historyVisible: false,
    messageTtl: 86400,
    announcement: '',
    lifetime: 259200,
});

/**
 * 重置表单为默认值。
 *
 * @returns {void}
 */
function resetForm() {
    form.title = '';
    form.visitorPermissions = ['title', 'member_count'];
    form.allowJoin = true;
    form.historyVisible = false;
    form.messageTtl = 86400;
    form.announcement = '';
    form.lifetime = 259200;
}

watch(() => props.open, (open) => {
    if (open) resetForm();
});

/**
 * 切换访客可见字段。
 *
 * @param {'title'|'member_count'} permission 字段名
 * @returns {void}
 */
function togglePermission(permission) {
    const index = form.visitorPermissions.indexOf(permission);
    if (index >= 0) {
        form.visitorPermissions.splice(index, 1);
    } else {
        form.visitorPermissions.push(permission);
    }
}

/**
 * 提交创建请求，并自动加入群组成为群主。
 *
 * @returns {Promise<void>}
 */
async function submit() {
    const messageTtl = Number(form.messageTtl);
    const lifetime = Number(form.lifetime);

    if (!Number.isFinite(messageTtl) || messageTtl <= 0 || messageTtl > 604800) {
        showToast('消息保留时间必须在 1 到 604800 秒之间。', 'error');
        return;
    }
    if (!Number.isFinite(lifetime) || lifetime <= 0 || lifetime > 604800) {
        showToast('群组寿命必须在 1 到 604800 秒之间。', 'error');
        return;
    }

    submitting.value = true;
    try {
        const response = await createGroup({
            title: form.title.trim() || 'New Group',
            visitor_permissions: form.visitorPermissions,
            allow_join: form.allowJoin,
            history_visible: form.historyVisible,
            message_ttl: messageTtl,
            announcement: form.announcement.trim() || null,
            lifetime,
        });
        const group = response.data;

        const nickname = state.preferences.defaultNickname.trim();
        const memberResponse = await joinGroup(group.id, nickname);
        const member = memberResponse.data;

        let title = group.title;
        try {
            const detail = await getGroup(group.id, member.token);
            title = detail?.data?.title || title;
        } catch {
            // 保留创建响应中的标题即可。
        }

        const now = Date.now() / 1000;
        upsertLocalGroup({
            groupId: group.id,
            title,
            memberId: member.id,
            token: member.token,
            lastFetchedAt: now,
            latestMessageAt: 0,
            unread: 0,
            joinedAt: now,
        });

        showToast('群组已创建，你是群主。', 'success');
        emit('created', group.id);
        emit('close');
    } catch (error) {
        showToast(error.message, 'error', 3600);
    } finally {
        submitting.value = false;
    }
}
</script>

<template>
    <BaseModal title="新建群组" :open="open" @close="emit('close')">
        <div class="field-row">
            <label class="field-label">群名</label>
            <input v-model="form.title" class="text-input" type="text" maxlength="64" placeholder="New Group" />
        </div>

        <div class="field-row">
            <label class="field-label">访客可见字段</label>
            <label class="level-option">
                <input
                    type="checkbox"
                    :checked="form.visitorPermissions.includes('title')"
                    @change="togglePermission('title')"
                />
                群名
            </label>
            <label class="level-option">
                <input
                    type="checkbox"
                    :checked="form.visitorPermissions.includes('member_count')"
                    @change="togglePermission('member_count')"
                />
                成员数
            </label>
        </div>

        <div class="settings-card" style="padding: 2px 14px; margin-bottom: 14px;">
            <label class="switch-label" style="cursor: default;">
                <span>允许新人加入</span>
                <button
                    class="switch"
                    :class="{ 'is-on': form.allowJoin }"
                    type="button"
                    @click="form.allowJoin = !form.allowJoin"
                ></button>
            </label>
            <label class="switch-label" style="cursor: default;">
                <span>历史消息对新成员可见</span>
                <button
                    class="switch"
                    :class="{ 'is-on': form.historyVisible }"
                    type="button"
                    @click="form.historyVisible = !form.historyVisible"
                ></button>
            </label>
        </div>

        <div class="field-row">
            <label class="field-label">消息保留时间（秒）</label>
            <input v-model.number="form.messageTtl" class="text-input" type="number" min="1" max="604800" />
            <span class="field-hint">默认 86400 秒（一天），最大 604800 秒（七天）。</span>
        </div>

        <div class="field-row">
            <label class="field-label">群公告</label>
            <textarea v-model="form.announcement" class="text-area" maxlength="1024" placeholder="可选，最多 1024 字符"></textarea>
        </div>

        <div class="field-row">
            <label class="field-label">群组寿命（秒）</label>
            <input v-model.number="form.lifetime" class="text-input" type="number" min="1" max="604800" />
            <span class="field-hint">多久没有群活动后自动解散，默认 259200 秒（三天）。</span>
        </div>

        <template #footer>
            <button class="ghost-button" type="button" @click="emit('close')">取消</button>
            <button class="primary-button" type="button" :disabled="submitting" @click="submit">
                <AppIcon name="plus" :size="15" />
                {{ submitting ? '创建中…' : '创建并加入' }}
            </button>
        </template>
    </BaseModal>
</template>
