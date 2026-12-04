/**
 * 后端 API 调用封装。
 *
 * 所有接口都位于 `/api/v1` 前缀下；响应体形如 `{ data, meta }`。
 * 失败时抛出 {@link ApiError}，携带 HTTP 状态码与服务端错误文案。
 */

const API_PREFIX = '/api/v1';

/**
 * 带状态码的 API 错误。
 */
export class ApiError extends Error {
    /**
     * @param {string} message 错误提示
     * @param {number} status HTTP 状态码
     * @param {unknown} [details] 服务端附加详情
     */
    constructor(message, status, details = null) {
        super(message);
        this.name = 'ApiError';
        this.status = status;
        this.details = details;
    }
}

/**
 * 从错误响应体中提取可读文案。
 *
 * @param {unknown} payload 响应体
 * @param {number} status HTTP 状态码
 * @returns {string}
 */
function extractErrorMessage(payload, status) {
    if (payload && typeof payload === 'object') {
        const detail = payload.detail ?? payload.message;
        if (typeof detail === 'string') return detail;
        if (Array.isArray(detail)) {
            return detail.map((item) => item?.msg || JSON.stringify(item)).join('；');
        }
        if (detail) return JSON.stringify(detail);
    }
    return `请求失败（HTTP ${status}）`;
}

/**
 * 发送一次 API 请求。
 *
 * @param {string} path 相对 `/api/v1` 的路径
 * @param {object} [options]
 * @param {'GET'|'POST'|'PATCH'|'DELETE'} [options.method]
 * @param {object} [options.body] JSON 请求体
 * @param {string} [options.token] 身份令牌
 * @param {object} [options.query] 查询参数
 * @returns {Promise<any>} 解析后的响应 JSON；204 时返回 null
 */
export async function request(path, options = {}) {
    const {
        method = 'GET',
        body = undefined,
        token = '',
        query = undefined,
    } = options;

    const url = new URL(API_PREFIX + path, window.location.origin);
    if (query) {
        for (const [key, value] of Object.entries(query)) {
            if (value === undefined || value === null || value === '') continue;
            url.searchParams.set(key, String(value));
        }
    }

    const headers = {};
    if (token) {
        headers.Authorization = `bearer ${token}`;
    }
    if (body !== undefined) {
        headers['Content-Type'] = 'application/json';
    }

    let response;
    try {
        response = await fetch(url.toString(), {
            method,
            headers,
            body: body !== undefined ? JSON.stringify(body) : undefined,
        });
    } catch (networkError) {
        throw new ApiError('无法连接服务器，请检查网络。', 0, networkError);
    }

    if (response.status === 204) {
        return null;
    }

    let payload = null;
    const contentType = response.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
        payload = await response.json().catch(() => null);
    }

    if (!response.ok) {
        throw new ApiError(
            extractErrorMessage(payload, response.status),
            response.status,
            payload,
        );
    }

    return payload;
}

/**
 * 查看群组信息。
 *
 * @param {string} groupId 群组 ID
 * @param {string} [token] 身份令牌
 * @returns {Promise<any>} 群组数据
 */
export function getGroup(groupId, token = '') {
    return request(`/groups/${encodeURIComponent(groupId)}`, { token });
}

/**
 * 创建群组。
 *
 * @param {object} payload 群组配置
 * @returns {Promise<any>}
 */
export function createGroup(payload) {
    return request('/groups', { method: 'POST', body: payload });
}

/**
 * 修改群组配置。
 *
 * @param {string} groupId 群组 ID
 * @param {string} token 群主身份令牌
 * @param {object} payload 修改内容
 * @returns {Promise<any>}
 */
export function updateGroup(groupId, token, payload) {
    return request(`/groups/${encodeURIComponent(groupId)}`, {
        method: 'PATCH',
        token,
        body: payload,
    });
}

/**
 * 解散群组。
 *
 * @param {string} groupId 群组 ID
 * @param {string} token 群主身份令牌
 * @returns {Promise<null>}
 */
export function dissolveGroup(groupId, token) {
    return request(`/groups/${encodeURIComponent(groupId)}`, {
        method: 'DELETE',
        token,
    });
}

/**
 * 分页查看群成员。
 *
 * @param {string} groupId 群组 ID
 * @param {string} token 身份令牌
 * @param {number} [page] 分页序号
 * @param {number} [pageSize] 分页大小
 * @returns {Promise<any>}
 */
export function listMembers(groupId, token, page = 1, pageSize = 100) {
    return request(`/groups/${encodeURIComponent(groupId)}/members`, {
        token,
        query: { page, page_size: pageSize },
    });
}

/**
 * 加入群组。
 *
 * @param {string} groupId 群组 ID
 * @param {string} [name] 昵称；留空则由后端随机生成
 * @returns {Promise<any>}
 */
export function joinGroup(groupId, name = '') {
    const body = name ? { name } : {};
    return request(`/groups/${encodeURIComponent(groupId)}/members`, {
        method: 'POST',
        body,
    });
}

/**
 * 查看成员信息。
 *
 * @param {string} groupId 群组 ID
 * @param {string} memberId 成员 ID
 * @param {string} token 身份令牌
 * @returns {Promise<any>}
 */
export function getMember(groupId, memberId, token) {
    return request(
        `/groups/${encodeURIComponent(groupId)}/members/${encodeURIComponent(memberId)}`,
        { token },
    );
}

/**
 * 修改自己的成员信息。
 *
 * @param {string} groupId 群组 ID
 * @param {string} memberId 成员 ID
 * @param {string} token 身份令牌
 * @param {object} payload 修改内容
 * @returns {Promise<any>}
 */
export function updateMember(groupId, memberId, token, payload) {
    return request(
        `/groups/${encodeURIComponent(groupId)}/members/${encodeURIComponent(memberId)}`,
        { method: 'PATCH', token, body: payload },
    );
}

/**
 * 退出群聊或踢出成员。
 *
 * @param {string} groupId 群组 ID
 * @param {string} memberId 成员 ID
 * @param {string} token 身份令牌
 * @returns {Promise<null>}
 */
export function leaveMember(groupId, memberId, token) {
    return request(
        `/groups/${encodeURIComponent(groupId)}/members/${encodeURIComponent(memberId)}`,
        { method: 'DELETE', token },
    );
}

/**
 * 查询消息 ID 列表。
 *
 * @param {string} groupId 群组 ID
 * @param {string} token 身份令牌
 * @param {object} [query] 查询参数
 * @returns {Promise<any>}
 */
export function listMessageIds(groupId, token, query = {}) {
    return request(`/groups/${encodeURIComponent(groupId)}/messages`, {
        token,
        query,
    });
}

/**
 * 查看单条消息。
 *
 * @param {string} groupId 群组 ID
 * @param {string} messageId 消息 ID
 * @param {string} token 身份令牌
 * @returns {Promise<any>}
 */
export function getMessage(groupId, messageId, token) {
    return request(
        `/groups/${encodeURIComponent(groupId)}/messages/${encodeURIComponent(messageId)}`,
        { token },
    );
}

/**
 * 发送消息。
 *
 * @param {string} groupId 群组 ID
 * @param {string} token 身份令牌
 * @param {object} payload 消息内容
 * @returns {Promise<any>}
 */
export function sendMessage(groupId, token, payload) {
    return request(`/groups/${encodeURIComponent(groupId)}/messages`, {
        method: 'POST',
        token,
        body: payload,
    });
}

/**
 * 撤回消息。
 *
 * @param {string} groupId 群组 ID
 * @param {string} messageId 消息 ID
 * @param {string} token 身份令牌
 * @returns {Promise<null>}
 */
export function recallMessage(groupId, messageId, token) {
    return request(
        `/groups/${encodeURIComponent(groupId)}/messages/${encodeURIComponent(messageId)}`,
        { method: 'DELETE', token },
    );
}
