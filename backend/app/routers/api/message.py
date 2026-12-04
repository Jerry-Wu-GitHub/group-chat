"""消息相关的 API 路由。"""

import time
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Response, status

from ...auth import (
    CurrentMember,
    ensure_group_member,
    require_group_or_404,
)
from ...common import get_database
from ...db import Message
from ...logic.groups import touch_group
from ..schemas import (
    ApiResponse,
    MessageCreateRequest,
    MessageSchema,
    PublicMessageSchema,
)


router = APIRouter(prefix="/groups", tags=["messages"])

DESCENDING_ORDERS = {"desc", "descending", "newest", "reverse"}
ASCENDING_ORDERS = {"asc", "ascending", "oldest", "time"}


def resolve_descending(
    order: str,
    descending: Optional[bool],
    reverse: Optional[bool],
    sort: Optional[str] = None,
    ascending: Optional[bool] = None,
) -> bool:
    """解析消息排序方向，兼容多种参数写法。

    Args:
        order: 排序规则字符串。
        descending: 显式指定的逆序开关。
        reverse: 显式指定的逆序开关（别名）。
        sort: 排序规则字符串（别名）。
        ascending: 显式指定的正序开关。

    Returns:
        是否按时间逆序排列。

    Raises:
        HTTPException: 排序规则无法识别时返回 422。
    """
    if descending is not None:
        return descending
    if reverse is not None:
        return reverse
    if ascending is not None:
        return not ascending

    normalized = (sort or order or "asc").strip().lower()
    if normalized in DESCENDING_ORDERS:
        return True
    if normalized in ASCENDING_ORDERS:
        return False
    raise HTTPException(
        status_code=422,
        detail="无法识别的排序规则。",
    )


def ensure_message_not_expired(message: Message, message_ttl: float) -> None:
    """检查消息是否已经超过保留时间。

    Args:
        message: 消息实体。
        message_ttl: 群组的消息保留时间，单位：秒。

    Raises:
        HTTPException: 消息已过期时返回 404。
    """
    if time.time() - message.create_at >= message_ttl:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="消息不存在或已被清理。",
        )


@router.get(
    "/{group_id}/messages",
    status_code=status.HTTP_200_OK,
    response_model_by_alias=False,
)
async def list_messages(
    group_id: str,
    member: CurrentMember,
    sender_id: Optional[str] = Query(default=None),
    start: Optional[float] = Query(default=None),
    end: Optional[float] = Query(default=None),
    order: str = Query(default="asc"),
    descending: Optional[bool] = Query(default=None),
    reverse: Optional[bool] = Query(default=None, include_in_schema=False),
    sort: Optional[str] = Query(default=None, include_in_schema=False),
    ascending: Optional[bool] = Query(default=None, include_in_schema=False),
    limit: Optional[int] = Query(default=None, ge=0),
    before: Optional[float] = Query(default=None),
    after: Optional[float] = Query(default=None),
) -> ApiResponse[List[str]]:
    """查看当前成员可见的消息 ID 列表。需要群成员身份。"""
    group = await require_group_or_404(group_id)
    ensure_group_member(member, group)

    is_descending = resolve_descending(order, descending, reverse, sort, ascending)
    message_ids, total = await get_database().query_message_ids(
        group_id=group.id,
        viewer_id=member.id,
        viewer_joined_at=member.create_at,
        history_visible=group.history_visible,
        not_before=time.time() - group.message_ttl,
        sender_id=sender_id,
        start=start,
        end=end,
        before=before,
        after=after,
        descending=is_descending,
        limit=limit,
    )
    return ApiResponse[List[str]](data=message_ids, meta={"total": total})


@router.get(
    "/{group_id}/messages/{message_id}",
    status_code=status.HTTP_200_OK,
    response_model_by_alias=False,
)
async def get_message(
    group_id: str,
    message_id: str,
    member: CurrentMember,
) -> ApiResponse[MessageSchema] | ApiResponse[PublicMessageSchema]:
    """查看单条消息。需要群成员身份且满足可见性规则。"""
    group = await require_group_or_404(group_id)
    ensure_group_member(member, group)

    record = await get_database().get_message_with_group(message_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="消息不存在或已撤回。",
        )
    message, message_group_id = record
    if message_group_id != group.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="消息不存在或已撤回。",
        )
    ensure_message_not_expired(message, group.message_ttl)

    if not group.history_visible and member.create_at > message.create_at:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="你入群时间晚于该消息，无法查看历史消息。",
        )

    is_sender = message.sender_id == member.id
    if not is_sender and message.target_ids is not None:
        if member.id not in message.target_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="这条消息不是发送给你的。",
            )

    if is_sender:
        return ApiResponse[MessageSchema](data=MessageSchema.from_message(message))
    return ApiResponse[PublicMessageSchema](
        data=PublicMessageSchema.from_message(message)
    )


@router.post(
    "/{group_id}/messages",
    status_code=status.HTTP_201_CREATED,
    response_model_by_alias=False,
)
async def send_message(
    group_id: str,
    payload: MessageCreateRequest,
    member: CurrentMember,
) -> ApiResponse[MessageSchema]:
    """发送消息。需要群成员身份。"""
    database = get_database()
    group = await require_group_or_404(group_id)
    ensure_group_member(member, group)

    if payload.target_ids is not None:
        group_members = await database.get_all_group_members(group.id)
        group_member_ids = {item.id for item in group_members}
        if any(target_id not in group_member_ids for target_id in payload.target_ids):
            raise HTTPException(
                status_code=422,
                detail="接收者列表中存在不属于该群的成员。",
            )

    message = Message(
        sender_id=member.id,
        target_ids=payload.target_ids,
        text=payload.text,
    )
    await database.add_message(group.id, message)
    await touch_group(database, group.id)
    return ApiResponse[MessageSchema](data=MessageSchema.from_message(message))


@router.delete(
    "/{group_id}/messages/{message_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def recall_message(
    group_id: str,
    message_id: str,
    member: CurrentMember,
) -> Response:
    """撤回消息。只有发送者本人可以操作。"""
    database = get_database()
    group = await require_group_or_404(group_id)
    ensure_group_member(member, group)

    record = await database.get_message_with_group(message_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="消息不存在或已撤回。",
        )
    message, message_group_id = record
    if message_group_id != group.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="消息不存在或已撤回。",
        )
    if message.sender_id != member.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只有发送者才能撤回这条消息。",
        )

    await database.delete_message(message.id)
    await touch_group(database, group.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["router"]
