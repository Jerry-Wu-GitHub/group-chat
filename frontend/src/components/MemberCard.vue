<script setup>
/**
 * 群成员卡片：显示头像、昵称，以及群主可用的管理操作。
 */

import { computed, onBeforeUnmount, onMounted } from 'vue';

import Avatar from './Avatar.vue';

const props = defineProps({
    /** 成员对象 */
    member: {
        type: Object,
        required: true,
    },
    /** 定位信息 { left, top } */
    position: {
        type: Object,
        default: () => ({ left: 0, top: 0 }),
    },
    /** 当前用户是否为群主 */
    canManage: {
        type: Boolean,
        default: false,
    },
    /** 当前用户 ID */
    currentMemberId: {
        type: String,
        default: '',
    },
    /** 群主成员 ID */
    ownerId: {
        type: String,
        default: '',
    },
});

const emit = defineEmits(['close', 'transfer', 'kick']);

const style = computed(() => ({
    left: `${props.position.left}px`,
    top: `${props.position.top}px`,
}));

const isSelf = computed(() => props.member.id === props.currentMemberId);
const isOwner = computed(() => props.member.id === props.ownerId);

let closeTimer = null;

/**
 * 点击卡片以外区域时关闭。
 *
 * @param {MouseEvent} event 点击事件
 * @returns {void}
 */
function onDocumentClick(event) {
    const target = event.target;
    if (!(target instanceof Element)) return;
    if (target.closest('.member-card')) return;
    emit('close');
}

onMounted(() => {
    closeTimer = window.setTimeout(() => {
        document.addEventListener('click', onDocumentClick);
    }, 0);
});

onBeforeUnmount(() => {
    window.clearTimeout(closeTimer);
    document.removeEventListener('click', onDocumentClick);
});
</script>

<template>
    <div class="member-card" :style="style" @click.stop>
        <Avatar
            class="member-card-avatar"
            :member-id="member.id"
            :name="member.name"
            :size="54"
        />
        <div class="member-card-name">{{ member.name }}</div>
        <div class="field-hint" style="margin-top: 4px;">
            {{ isSelf ? '这是你自己' : (isOwner ? '群主' : '群成员') }}
        </div>

        <div
            v-if="canManage && !isSelf"
            class="member-card-actions"
        >
            <button class="ghost-button" type="button" @click="emit('transfer', member)">
                转让群主
            </button>
            <button class="danger-button" type="button" @click="emit('kick', member)">
                踢出群组
            </button>
        </div>
    </div>
</template>
