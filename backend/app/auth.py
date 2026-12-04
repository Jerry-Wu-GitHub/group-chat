"""身份认证与权限检查辅助函数。

身份认证约定：请求头 ``Authorization: bearer {token}``。
"""

import time
from typing import Annotated, Optional

from fastapi import Depends, Header, HTTPException, status

from .common import get_database
from .db import Group, Member
from .logic.groups import delete_group_cascade


def parse_bearer_token(authorization: Optional[str]) -> Optional[str]:
    """从 ``Authorization`` 请求头中解析身份令牌。

    Args:
        authorization: 原始请求头值。

    Returns:
        身份令牌；请求头缺失或格式不正确时返回 ``None``。
    """
    if not authorization:
        return None
    parts = authorization.strip().split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1]


async def get_optional_member(
    authorization: Annotated[Optional[str], Header()] = None,
) -> Optional[Member]:
    """尝试根据请求头解析群成员身份。

    Args:
        authorization: ``Authorization`` 请求头。

    Returns:
        对应的成员对象；没有认证信息或令牌无效时返回 ``None``。
    """
    token = parse_bearer_token(authorization)
    if token is None:
        return None
    database = get_database()
    await database.initialize()
    return await database.get_member_by_token(token)


async def require_member(
    authorization: Annotated[Optional[str], Header()] = None,
) -> Member:
    """要求请求携带有效的群成员身份。

    Args:
        authorization: ``Authorization`` 请求头。

    Returns:
        当前认证的成员对象。

    Raises:
        HTTPException: 未认证或令牌无效时返回 401。
    """
    member = await get_optional_member(authorization)
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未认证或身份令牌无效。",
        )
    return member


async def require_group_or_404(group_id: str) -> Group:
    """读取群组，不存在时抛出 404。

    Args:
        group_id: 群组 ID。

    Returns:
        群组对象。

    Raises:
        HTTPException: 群组不存在时返回 404。
    """
    database = get_database()
    await database.initialize()
    group = await database.get_group(group_id)
    if group is not None and time.time() - group.last_active_at >= group.lifetime:
        await delete_group_cascade(database, group.id)
        group = None
    if group is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="群组不存在或已解散。",
        )
    return group


def ensure_group_member(member: Member, group: Group) -> None:
    """检查成员是否属于指定群组。

    Args:
        member: 当前认证成员。
        group: 目标群组。

    Raises:
        HTTPException: 成员不属于该群时返回 403。
    """
    if member.group_id != group.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="你不是该群组成员，无权执行此操作。",
        )


def ensure_group_owner(member: Member, group: Group) -> None:
    """检查成员是否为群主。

    Args:
        member: 当前认证成员。
        group: 目标群组。

    Raises:
        HTTPException: 成员不是群主时返回 403。
    """
    if group.owner_id != member.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只有群主才能执行此操作。",
        )


CurrentMember = Annotated[Member, Depends(require_member)]


__all__ = [
    "CurrentMember",
    "ensure_group_member",
    "ensure_group_owner",
    "get_optional_member",
    "parse_bearer_token",
    "require_group_or_404",
    "require_member",
]
