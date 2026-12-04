<script setup>
/**
 * 群设置抽屉：群信息、成员、公告、本地备注与成员操作。
 */

import { computed, ref, watch } from 'vue';

import AppIcon from './AppIcon.vue';
import Avatar from './Avatar.vue';
import {
    leaveMember,
    updateGroup,
    updateMember,
    dissolveGroup,
} from '@/utils/api.js';
import {
    removeLocalGroup,
    updateLocalGroup,
} from '@/state/appState.js';
import { showToast } from '@/state/toast.js';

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
    /** 服务端群组信息 */
    groupInfo: {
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

const emit = defineEmits([
    'close',
    'refresh',
    'left',
    'dissolved',
    'group-updated',
    'open-member',
]);

const titleDraft = ref('');
const announcementDraft = ref('');
const nicknameDraft = ref('');
const messageTtlDraft = ref(86400);
const lifetimeDraft = ref(259200);
const saving = ref(false);

const canManage = computed(() => {
    return Boolean(props.groupInfo && props.groupInfo.owner_id === props.currentMemberId);
});

const currentMember = computed(() => {
    return props.members.find((member) => member.id === props.currentMemberId) || null;
});

const ownerName = computed(() => {
    const ownerId = props.groupInfo?.owner_id;
    if (!ownerId) return '无';
    return props.members.find((member) => member.id === ownerId)?.name || 'Deactivated';
});

watch(
    () => [props.groupInfo, props.open],
    () => {
        if (!props.groupInfo) return;
        titleDraft.value = props.groupInfo.title || '';
        announcementDraft.value = props.groupInfo.announcement || '';
        messageTtlDraft.value = props.groupInfo.message_ttl || 86400;
        lifetimeDraft.value = props.groupInfo.lifetime || 259200;
    },
    { immediate: true },
);

watch(
    () => currentMember.value,
    (member) => {
        if (member) nicknameDraft.value = member.name;
    },
    { immediate: true },
);

/**
 * 保存群名。
 *
 * @returns {Promise<void>}
 */
async function saveTitle() {
    if (!props.group || !canManage.value) return;
    saving.value = true;
    try {
        const response = await updateGroup(props.group.groupId, props.group.token, {
            title: titleDraft.value.trim() || 'New Group',
        });
        emit('group-updated', response.data);
        emit('refresh');
        showToast('群名已更新。', 'success');
    } catch (error) {
        showToast(error.message, 'error');
    } finally {
        saving.value = false;
    }
}

/**
 * 保存群公告。
 *
 * @returns {Promise<void>}
 */
async function saveAnnouncement() {
    if (!props.group || !canManage.value) return;
    saving.value = true;
    try {
        const response = await updateGroup(props.group.groupId, props.group.token, {
            announcement: announcementDraft.value.trim() || null,
        });
        emit('group-updated', response.data);
        emit('refresh');
        showToast('群公告已更新。', 'success');
    } catch (error) {
        showToast(error.message, 'error');
    } finally {
        saving.value = false;
    }
}

/**
 * 保存自己的昵称。
 *
 * @returns {Promise<void>}
 */
async function saveNickname() {
    if (!props.group || !currentMember.value) return;
    const name = nicknameDraft.value.trim();
    if (!name) {
        showToast('昵称不能为空。', 'error');
        return;
    }
    saving.value = true;
    try {
        await updateMember(
            props.group.groupId,
            props.group.memberId,
            props.group.token,
            { name },
        );
        emit('refresh');
        showToast('昵称已更新。', 'success');
    } catch (error) {
        showToast(error.message, 'error');
    } finally {
        saving.value = false;
    }
}

/**
 * 修改一项群设置。
 *
 * @param {object} patch 需要修改的字段
 * @returns {Promise<void>}
 */
async function saveGroupPatch(patch) {
    if (!props.group || !canManage.value) return;
    saving.value = true;
    try {
        const response = await updateGroup(
            props.group.groupId,
            props.group.token,
            patch,
        );
        emit('group-updated', response.data);
        emit('refresh');
        showToast('群设置已更新。', 'success');
    } catch (error) {
        showToast(error.message, 'error');
    } finally {
        saving.value = false;
    }
}

/**
 * 切换是否允许加入。
 *
 * @returns {Promise<void>}
 */
async function toggleAllowJoin() {
    if (!props.groupInfo) return;
    await saveGroupPatch({ allow_join: !props.groupInfo.allow_join });
}

/**
 * 切换历史消息可见性。
 *
 * @returns {Promise<void>}
 */
async function toggleHistoryVisible() {
    if (!props.groupInfo) return;
    await saveGroupPatch({ history_visible: !props.groupInfo.history_visible });
}

/**
 * 保存消息保留时间。
 *
 * @returns {Promise<void>}
 */
async function saveMessageTtl() {
    const value = Number(messageTtlDraft.value);
    if (!Number.isFinite(value) || value <= 0 || value > 604800) {
        showToast('消息保留时间必须在 1 到 604800 秒之间。', 'error');
        return;
    }
    await saveGroupPatch({ message_ttl: value });
}

/**
 * 保存群组寿命。
 *
 * @returns {Promise<void>}
 */
async function saveLifetime() {
    const value = Number(lifetimeDraft.value);
    if (!Number.isFinite(value) || value <= 0 || value > 604800) {
        showToast('群组寿命必须在 1 到 604800 秒之间。', 'error');
        return;
    }
    await saveGroupPatch({ lifetime: value });
}

/**
 * 保存本地群组备注。
 *
 * @param {Event} event 输入事件
 * @returns {void}
 */
function onRemarkInput(event) {
    if (!props.group) return;
    updateLocalGroup(props.group.groupId, { remark: event.target.value });
}

/**
 * 切换置顶（仅本地）。
 *
 * @returns {void}
 */
function togglePinned() {
    if (!props.group) return;
    updateLocalGroup(props.group.groupId, { pinned: !props.group.pinned });
}

/**
 * 退出群组。
 *
 * @returns {Promise<void>}
 */
async function leaveGroup() {
    if (!props.group) return;
    if (!window.confirm('确定要退出该群组吗？')) return;
    try {
        await leaveMember(props.group.groupId, props.group.memberId, props.group.token);
        removeLocalGroup(props.group.groupId);
        emit('left');
        emit('close');
        showToast('已退出群组。', 'success');
    } catch (error) {
        showToast(error.message, 'error');
    }
}

/**
 * 解散群组。
 *
 * @returns {Promise<void>}
 */
async function dissolve() {
    if (!props.group) return;
    if (!window.confirm('确定要解散该群组吗？此操作不可撤销，所有成员与消息都会被删除。')) {
        return;
    }
    try {
        await dissolveGroup(props.group.groupId, props.group.token);
        removeLocalGroup(props.group.groupId);
        emit('dissolved');
        emit('close');
        showToast('群组已解散。', 'success');
    } catch (error) {
        showToast(error.message, 'error');
    }
}

/**
 * 点击成员条目。
 *
 * @param {object} member 成员
 * @param {MouseEvent} event 点击事件
 * @returns {void}
 */
function onMemberClick(member, event) {
    emit('open-member', member, event);
}
</script>

<template>
    <Teleport to="body">
        <div v-if="open" class="overlay" @click.self="emit('close')"></div>
        <aside v-if="open" class="group-drawer">
            <div class="drawer-header">
                <span class="drawer-title">群设置</span>
                <button class="icon-button" type="button" @click="emit('close')">
                    <AppIcon name="close" />
                </button>
            </div>

            <div class="drawer-body">
                <template v-if="groupInfo">
                    <section class="group-section">
                        <div class="group-section-title">群组名称</div>
                        <div v-if="canManage" class="inline-edit">
                            <input v-model="titleDraft" class="text-input" maxlength="64" />
                            <button class="primary-button" type="button" :disabled="saving" @click="saveTitle">保存</button>
                        </div>
                        <div v-else class="group-value">{{ groupInfo.title }}</div>
                    </section>

                    <section class="group-section">
                        <div class="group-section-title">
                            <span>成员（{{ members.length }}）</span>
                            <span v-if="groupInfo.owner_id" style="text-transform: none; font-weight: 500;">
                                群主：{{ ownerName }}
                            </span>
                        </div>
                        <div class="member-scroller">
                            <div
                                v-for="member in members"
                                :key="member.id"
                                class="member-list-item"
                                @click.stop="onMemberClick(member, $event)"
                            >
                                <Avatar :member-id="member.id" :name="member.name" :size="24" />
                                <span class="member-list-name">{{ member.name }}</span>
                                <span v-if="member.id === currentMemberId" class="member-list-you">我</span>
                                <span v-if="member.id === groupInfo.owner_id" class="member-list-owner">群主</span>
                            </div>
                            <div v-if="members.length === 0" class="field-hint" style="padding: 8px;">暂无成员</div>
                        </div>
                    </section>

                    <section class="group-section">
                        <div class="group-section-title">群公告</div>
                        <div v-if="canManage" class="inline-edit">
                            <textarea v-model="announcementDraft" class="text-area" maxlength="1024" style="min-height: 72px;"></textarea>
                            <button class="primary-button" type="button" :disabled="saving" @click="saveAnnouncement">保存</button>
                        </div>
                        <div v-else class="group-value" :class="{ muted: !groupInfo.announcement }">
                            {{ groupInfo.announcement || '暂无群公告' }}
                        </div>
                    </section>

                    <section class="group-section">
                        <div class="group-section-title">群组备注（仅本地）</div>
                        <input
                            class="text-input"
                            type="text"
                            :value="group?.remark || ''"
                            placeholder="给这个群起一个本地备注"
                            style="font-size: 0.84em;"
                            @input="onRemarkInput"
                        />
                    </section>

                    <section class="group-section">
                        <div class="group-section-title">我在本群的昵称</div>
                        <div class="inline-edit">
                            <input v-model="nicknameDraft" class="text-input" maxlength="16" />
                            <button class="primary-button" type="button" :disabled="saving" @click="saveNickname">保存</button>
                        </div>
                    </section>

                    <section class="group-section">
                        <label class="switch-label">
                            <span>设为置顶</span>
                            <button
                                class="switch"
                                :class="{ 'is-on': group?.pinned }"
                                type="button"
                                @click="togglePinned"
                            ></button>
                        </label>
                        <label class="switch-label">
                            <span>允许新人入群</span>
                            <button
                                class="switch"
                                :class="{ 'is-on': groupInfo.allow_join }"
                                type="button"
                                :style="{ opacity: canManage ? 1 : 0.5 }"
                                :disabled="!canManage || saving"
                                @click="toggleAllowJoin"
                            ></button>
                        </label>
                        <label class="switch-label">
                            <span>历史消息可见</span>
                            <button
                                class="switch"
                                :class="{ 'is-on': groupInfo.history_visible }"
                                type="button"
                                :style="{ opacity: canManage ? 1 : 0.5 }"
                                :disabled="!canManage || saving"
                                @click="toggleHistoryVisible"
                            ></button>
                        </label>
                    </section>

                    <section class="group-section">
                        <div class="group-section-title">消息保留时间（秒）</div>
                        <div v-if="canManage" class="inline-edit">
                            <input v-model.number="messageTtlDraft" class="text-input" type="number" min="1" max="604800" />
                            <button class="primary-button" type="button" :disabled="saving" @click="saveMessageTtl">保存</button>
                        </div>
                        <div v-else class="group-value">{{ Math.round(groupInfo.message_ttl) }} 秒</div>
                    </section>

                    <section class="group-section">
                        <div class="group-section-title">群组寿命（秒）</div>
                        <div v-if="canManage" class="inline-edit">
                            <input v-model.number="lifetimeDraft" class="text-input" type="number" min="1" max="604800" />
                            <button class="primary-button" type="button" :disabled="saving" @click="saveLifetime">保存</button>
                        </div>
                        <div v-else class="group-value">{{ Math.round(groupInfo.lifetime) }} 秒</div>
                        <div class="field-hint" style="margin-top: 5px;">
                            多久没有群活动后自动解散，最大 604800 秒（七天）。
                        </div>
                    </section>

                    <div class="drawer-actions">
                        <button class="ghost-button" type="button" @click="leaveGroup">
                            <AppIcon name="logout" :size="15" />
                            退出群组
                        </button>
                        <button
                            v-if="canManage"
                            class="danger-button"
                            type="button"
                            @click="dissolve"
                        >
                            <AppIcon name="trash" :size="15" />
                            解散群组
                        </button>
                    </div>
                </template>
                <div v-else class="group-value muted">正在加载群信息…</div>
            </div>
        </aside>
    </Teleport>
</template>
