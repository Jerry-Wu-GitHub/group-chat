"""群成员相关的 API 路由。"""

import time
from typing import Any, List, Optional

from fastapi import APIRouter, HTTPException, Query, Response, status

from ...auth import (
    CurrentMember,
    ensure_group_member,
    require_group_or_404,
)
from ...common import get_database
from ...constants import DEFAULT_MEMBER_PAGE_SIZE
from ...db import Member
from ...logic.groups import (
    create_system_message,
    delete_group_cascade,
    touch_group,
)
from ..schemas import (
    ApiResponse,
    MemberCreateRequest,
    MemberSchema,
    MemberUpdateRequest,
    PublicMemberSchema,
)


router = APIRouter(prefix="/groups", tags=["members"])


def resolve_page_size(
    page_size: Optional[int],
    page_size_camel: Optional[int],
) -> int:
    """解析分页大小，兼容 ``page_size`` 与 ``pageSize`` 两种写法。

    Args:
        page_size: 蛇形命名参数。
        page_size_camel: 小驼峰命名参数。

    Returns:
        最终使用的分页大小。
    """
    if page_size is not None:
        return page_size
    if page_size_camel is not None:
        return page_size_camel
    return DEFAULT_MEMBER_PAGE_SIZE


@router.get(
    "/{group_id}/members",
    status_code=status.HTTP_200_OK,
    response_model_by_alias=False,
)
async def list_members(
    group_id: str,
    member: CurrentMember,
    page: int = Query(default=1, ge=1),
    page_size: Optional[int] = Query(
        default=None,
        ge=1,
    ),
    page_size_camel: Optional[int] = Query(
        default=None,
        alias="pageSize",
        ge=1,
        include_in_schema=False,
    ),
) -> ApiResponse[List[List[Any]]]:
    """分页查看群内所有成员。需要群成员身份。"""
    group = await require_group_or_404(group_id)
    ensure_group_member(member, group)

    size = resolve_page_size(page_size, page_size_camel)
    members, total = await get_database().get_group_members_page(
        group_id,
        page,
        size,
    )
    data = [[item.id, item.name] for item in members]
    return ApiResponse[List[List[Any]]](
        data=data,
        meta={"total": total, "page": page, "pageSize": size},
    )


@router.post(
    "/{group_id}/members",
    status_code=status.HTTP_201_CREATED,
    response_model_by_alias=False,
)
async def join_group(
    group_id: str,
    payload: Optional[MemberCreateRequest] = None,
) -> ApiResponse[MemberSchema]:
    """加入群组。

    如果群主为空，本次入群的成员自动成为群主，即使群不允许新人加入。
    """
    database = get_database()
    group = await require_group_or_404(group_id)

    if group.owner_id is not None and not group.allow_join:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="该群不允许新人加入。",
        )

    name = payload.name if payload is not None else None
    member = Member(name=name, group_id=group.id) if name else Member(group_id=group.id)
    await database.add_member(member)

    now = time.time()
    if group.owner_id is None:
        await database.update_group_fields(
            group.id,
            {"owner_id": member.id, "last_active_at": now},
        )
    else:
        await database.update_group_last_active(group.id, now)

    return ApiResponse[MemberSchema](data=MemberSchema.from_member(member))


@router.get(
    "/{group_id}/members/me",
    status_code=status.HTTP_200_OK,
    response_model_by_alias=False,
)
async def get_my_member(
    group_id: str,
    member: CurrentMember,
) -> ApiResponse[MemberSchema]:
    """查看自己在群内的成员信息。需要群成员身份。"""
    group = await require_group_or_404(group_id)
    ensure_group_member(member, group)
    return ApiResponse[MemberSchema](data=MemberSchema.from_member(member))


@router.get(
    "/{group_id}/members/{member_id}",
    status_code=status.HTTP_200_OK,
    response_model_by_alias=False,
)
async def get_member(
    group_id: str,
    member_id: str,
    member: CurrentMember,
) -> ApiResponse[MemberSchema] | ApiResponse[PublicMemberSchema]:
    """查看成员信息。本人可以看到令牌，其他人看不到。"""
    group = await require_group_or_404(group_id)
    ensure_group_member(member, group)

    target = await get_database().get_member(member_id)
    if target is None or target.group_id != group.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="成员不存在或已退群。",
        )

    if target.id == member.id:
        return ApiResponse[MemberSchema](data=MemberSchema.from_member(target))
    return ApiResponse[PublicMemberSchema](
        data=PublicMemberSchema.from_member(target)
    )


@router.patch(
    "/{group_id}/members/{member_id}",
    status_code=status.HTTP_200_OK,
    response_model_by_alias=False,
)
async def update_member(
    group_id: str,
    member_id: str,
    payload: MemberUpdateRequest,
    member: CurrentMember,
) -> ApiResponse[MemberSchema]:
    """修改群成员信息。目前仅支持修改昵称，且只有本人可以操作。"""
    group = await require_group_or_404(group_id)
    ensure_group_member(member, group)

    target = await get_database().get_member(member_id)
    if target is None or target.group_id != group.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="成员不存在或已退群。",
        )
    if target.id != member.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只能修改自己的成员信息。",
        )

    updated = await get_database().update_member_name(target.id, payload.name)
    await touch_group(get_database(), group.id)
    return ApiResponse[MemberSchema](data=MemberSchema.from_member(updated))


@router.delete(
    "/{group_id}/members/{member_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def leave_or_kick_member(
    group_id: str,
    member_id: str,
    member: CurrentMember,
) -> Response:
    """退出群聊，或由群主踢出成员。

    群主退群时，群主权限会随机转移给一位剩余成员；如果群内再无
    成员，则群组自动解散。
    """
    database = get_database()
    group = await require_group_or_404(group_id)
    ensure_group_member(member, group)

    target = await database.get_member(member_id)
    if target is None or target.group_id != group.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="成员不存在或已退群。",
        )

    is_owner = group.owner_id == member.id
    if target.id != member.id and not is_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只有群主才能踢出其他成员。",
        )

    target_was_owner = group.owner_id == target.id
    await database.delete_member(target.id)

    if target_was_owner:
        remaining = await database.get_random_group_member(group.id)
        if remaining is None:
            await delete_group_cascade(database, group.id)
            return Response(status_code=status.HTTP_204_NO_CONTENT)

        await database.update_group_fields(
            group.id,
            {"owner_id": remaining.id, "last_active_at": time.time()},
        )
        await create_system_message(
            database,
            group.id,
            f"群主已转让给 {remaining.name}。",
        )
    else:
        await touch_group(database, group.id)

    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["router"]
