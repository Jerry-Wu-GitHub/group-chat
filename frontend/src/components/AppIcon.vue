<script setup>
/**
 * 内联 SVG 图标组件。
 */

import { computed } from 'vue';

const props = defineProps({
    /** 图标名称 */
    name: {
        type: String,
        required: true,
    },
    /** 尺寸（像素） */
    size: {
        type: [Number, String],
        default: 18,
    },
});

const ICONS = {
    search: '<circle cx="11" cy="11" r="7"></circle><path d="m20 20-3.6-3.6"></path>',
    plus: '<path d="M12 5v14M5 12h14"></path>',
    settings: '<circle cx="12" cy="12" r="3.2"></circle><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.87l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.7 1.7 0 0 0-1.87-.34 1.7 1.7 0 0 0-1 1.55V21a2 2 0 1 1-4 0v-.09a1.7 1.7 0 0 0-1.11-1.55 1.7 1.7 0 0 0-1.87.34l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-1.55-1H3a2 2 0 1 1 0-4h.09A1.7 1.7 0 0 0 4.6 8.9a1.7 1.7 0 0 0-.34-1.87l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.7 1.7 0 0 0 8.96 4.6 1.7 1.7 0 0 0 10 3.05V3a2 2 0 1 1 4 0v.09a1.7 1.7 0 0 0 1.01 1.55 1.7 1.7 0 0 0 1.87-.34l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.7 1.7 0 0 0-.34 1.87V9a1.7 1.7 0 0 0 1.55 1H21a2 2 0 1 1 0 4h-.09a1.7 1.7 0 0 0-1.51 1Z"></path>',
    clock: '<circle cx="12" cy="12" r="9"></circle><path d="M12 7v5l3.5 2"></path>',
    share: '<circle cx="18" cy="5" r="3"></circle><circle cx="6" cy="12" r="3"></circle><circle cx="18" cy="19" r="3"></circle><path d="m8.6 10.6 6.8-4M8.6 13.4l6.8 4"></path>',
    send: '<path d="m22 2-7 20-4-9-9-4Z"></path><path d="M22 2 11 13"></path>',
    'chevron-down': '<path d="m6 9 6 6 6-6"></path>',
    'chevron-up': '<path d="m6 15 6-6 6 6"></path>',
    close: '<path d="m6 6 12 12M18 6 6 18"></path>',
    copy: '<rect x="9" y="9" width="11" height="11" rx="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>',
    pin: '<path d="M12 17v5"></path><path d="M5 17h14l-1.5-4.5V5H18l-6-3-6 3h.5v7.5Z"></path>',
    trash: '<path d="M3 6h18M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"></path><path d="M10 11v6M14 11v6"></path>',
    logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path><path d="m16 17 5-5-5-5M21 12H9"></path>',
    users: '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path><circle cx="9" cy="7" r="4"></circle><path d="M23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"></path>',
    menu: '<path d="M4 6h16M4 12h16M4 18h16"></path>',
    check: '<path d="m5 12 5 5L20 7"></path>',
    edit: '<path d="M12 20h9"></path><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"></path>',
    upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><path d="m17 8-5-5-5 5M12 3v12"></path>',
    download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><path d="m7 10 5 5 5-5M12 15V3"></path>',
    warning: '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"></path><path d="M12 9v4M12 17h.01"></path>',
    message: '<path d="M21 11.5a8.4 8.4 0 0 1-8.5 8.4 8.9 8.9 0 0 1-3.8-.8L3 21l1.9-5.4a8.2 8.2 0 0 1-.9-4A8.4 8.4 0 0 1 12.5 3a8.4 8.4 0 0 1 8.5 8.5Z"></path>',
    crown: '<path d="m3 7 4.5 4L12 4l4.5 7L21 7l-2 11H5Z"></path>',
    'arrow-left': '<path d="M19 12H5M12 19l-7-7 7-7"></path>',
    select: '<rect x="3" y="3" width="18" height="18" rx="3"></rect><path d="m8 12 3 3 5-6"></path>',
    palette: '<circle cx="12" cy="12" r="9"></circle><path d="M12 3a9 9 0 0 0 0 18c1.2 0 1.8-.9 1.5-2-.2-.9.3-1.7 1.2-1.7H17a4 4 0 0 0 4-4c0-5.5-4-10.3-9-10.3Z"></path><circle cx="7.5" cy="10.5" r=".8" fill="currentColor"></circle><circle cx="12" cy="7.5" r=".8" fill="currentColor"></circle><circle cx="16.5" cy="10.5" r=".8" fill="currentColor"></circle>',
    broom: '<path d="m19 3-7 7M14 6l4 4M13 8l3 3-7 7-5 2 2-5Z"></path>',
};

const innerHtml = computed(() => ICONS[props.name] || ICONS.message);
const pixelSize = computed(() => `${props.size}px`);
</script>

<template>
    <svg
        :width="pixelSize"
        :height="pixelSize"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="1.8"
        stroke-linecap="round"
        stroke-linejoin="round"
        aria-hidden="true"
        v-html="innerHtml"
    ></svg>
</template>
