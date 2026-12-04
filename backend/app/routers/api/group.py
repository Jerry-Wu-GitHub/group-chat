"""群组相关的 API 路由。"""

import time
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status

from ...auth import (
    CurrentMember,
    ensure_group_owner,
    get_optional_member,
    require_group_or_404,
)
from ...common import get_database
from ...db import Group, Member
from ...logic.groups import create_system_message, delete_group_cascade
from ..schemas import (
    ApiResponse,
    GroupCreateRequest,
    GroupSchema,
    GroupUpdateRequest,
)


router = APIRouter(prefix="/groups", tags=["groups"])


def build_public_group_view(
    group: Group,
    member_count: int,
) -> Dict[str, Any]:
    """构建访客可见的群组信息。

    Args:
        group: 群组实体。
        member_count: 群组成员数量。

    Returns:
        只包含公开字段的字典。
    """
    data: Dict[str, Any] = {
        "group_id": group.id,
        "allow_join": group.allow_join,
    }
    if "title" in group.visitor_permissions:
        data["title"] = group.title
    if "member_count" in group.visitor_permissions:
        data["member_count"] = member_count
    return data


@router.get(
    "/{group_id}",
    status_code=status.HTTP_200_OK,
    response_model_by_alias=False,
)
async def get_group(
    group_id: str,
    member: Optional[Member] = Depends(get_optional_member),
) -> ApiResponse[GroupSchema] | ApiResponse[Dict[str, Any]]:
    """查看群组信息。

    群成员会得到群组的全部字段；访客只能看到群 ID、是否允许加入
    以及群组设置中允许公开的字段。
    """
    database = get_database()
    group = await require_group_or_404(group_id)

    if member is not None and member.group_id == group.id:
        return ApiResponse[GroupSchema](data=GroupSchema.from_group(group))

    member_count = await database.count_group_members(group.id)
    return ApiResponse[Dict[str, Any]](
        data=build_public_group_view(group, member_count)
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model_by_alias=False,
)
async def create_group(payload: GroupCreateRequest) -> ApiResponse[GroupSchema]:
    """创建一个群组。

    新群组默认没有群主，第一位加入的成员会自动成为群主。
    """
    group = Group(
        title=payload.title,
        visitor_permissions=list(payload.visitor_permissions),
        allow_join=payload.allow_join,
        history_visible=payload.history_visible,
        message_ttl=payload.message_ttl,
        announcement=payload.announcement,
        lifetime=payload.lifetime,
    )
    await get_database().add_group(group)
    return ApiResponse[GroupSchema](data=GroupSchema.from_group(group))


def collect_group_updates(payload: GroupUpdateRequest) -> Dict[str, Any]:
    """从请求体中提取需要更新的字段，并拒绝非法的空值。

    Args:
        payload: 修改群组请求。

    Returns:
        字段名到新值的映射。

    Raises:
        HTTPException: 不允许为空的字段被显式传入 ``null`` 时返回 422。
    """
    provided = payload.model_dump(exclude_unset=True)
    nullable_fields = {"announcement"}
    for field_name, value in provided.items():
        if value is None and field_name not in nullable_fields:
            raise HTTPException(
                status_code=422,
                detail=f"字段 {field_name} 不能为 null。",
            )
    return provided


async def resolve_new_owner(
    owner_id: str,
    group_id: str,
) -> Member:
    """校验新群主是否存在于群组中。

    Args:
        owner_id: 新群主成员 ID。
        group_id: 群组 ID。

    Returns:
        新的群主成员对象。

    Raises:
        HTTPException: 成员不存在或不在该群时返回 422。
    """
    new_owner = await get_database().get_member(owner_id)
    if new_owner is None or new_owner.group_id != group_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="指定的群主 ID 不存在或不在该群中。",
        )
    return new_owner


async def build_change_messages(
    group_id: str,
    updates: Dict[str, Any],
) -> None:
    """为群名、群公告、群主变更写入系统消息。

    Args:
        group_id: 群组 ID。
        updates: 已经确认发生变化并准备写入的字段。
    """
    database = get_database()
    if "title" in updates:
        await create_system_message(
            database,
            group_id,
            f"群名已修改为“{updates['title']}”。",
        )
    if "announcement" in updates:
        announcement = updates["announcement"]
        text = "群公告已更新。" if announcement else "群公告已清空。"
        await create_system_message(database, group_id, text)
    if "owner_id" in updates:
        new_owner = await database.get_member(updates["owner_id"])
        if new_owner is not None:
            await create_system_message(
                database,
                group_id,
                f"群主已转让给 {new_owner.name}。",
            )


@router.patch(
    "/{group_id}",
    status_code=status.HTTP_200_OK,
    response_model_by_alias=False,
)
async def update_group(
    group_id: str,
    payload: GroupUpdateRequest,
    member: CurrentMember,
) -> ApiResponse[GroupSchema]:
    """修改群组设置。需要群主权限。"""
    database = get_database()
    group = await require_group_or_404(group_id)
    ensure_group_owner(member, group)

    requested_updates = collect_group_updates(payload)

    if "owner_id" in requested_updates:
        await resolve_new_owner(requested_updates["owner_id"], group_id)

    updates: Dict[str, Any] = {}
    for field_name, value in requested_updates.items():
        if getattr(group, field_name) != value:
            updates[field_name] = value

    if not updates:
        return ApiResponse[GroupSchema](data=GroupSchema.from_group(group))

    updates["last_active_at"] = time.time()
    updated_group = await database.update_group_fields(group_id, updates)
    if updated_group is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="群组不存在或已解散。",
        )

    await build_change_messages(group_id, {
        key: value for key, value in updates.items() if key != "last_active_at"
    })
    return ApiResponse[GroupSchema](data=GroupSchema.from_group(updated_group))


@router.delete("/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
async def dissolve_group(group_id: str, member: CurrentMember) -> Response:
    """解散群组。需要群主权限。"""
    group = await require_group_or_404(group_id)
    ensure_group_owner(member, group)
    await delete_group_cascade(get_database(), group.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["router"]
