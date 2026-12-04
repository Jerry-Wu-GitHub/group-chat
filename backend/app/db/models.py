"""数据库实体模型。

本模块使用 Pydantic dataclass 描述群组、成员、消息三个持久化实体，
字段名统一使用蛇形命名法，约束尽量写在 ``Field`` 中。
"""

import time
from typing import List, Literal, Optional, Union
from uuid import uuid4

from faker import Faker
from pydantic import Field
from pydantic.dataclasses import dataclass

from ..constants import (
    DEFAULT_GROUP_LIFETIME,
    DEFAULT_MESSAGE_TTL,
    MAX_GROUP_ANNOUNCEMENT_LENGTH,
    MAX_GROUP_TITLE_LENGTH,
    MAX_MEMBER_NAME_LENGTH,
    MAX_MESSAGE_TTL,
    MIN_MEMBER_NAME_LENGTH,
)


Real = Union[int, float]

GroupID = str
MemberID = str
MessageID = str
IdentityToken = str

_faker = Faker()


def generate_member_name() -> str:
    """生成一个符合长度限制的随机昵称。

    Returns:
        不超过 16 个字符的随机英文姓名。
    """
    return _faker.name()[:MAX_MEMBER_NAME_LENGTH]


@dataclass
class Group:
    """群组实体。"""

    id: GroupID = Field(
        description="群组的唯一标识符（UUID）",
        default_factory=lambda: str(uuid4()),
    )

    title: str = Field(
        description="群名，长度不超过 64 个字符",
        default="New Group",
        max_length=MAX_GROUP_TITLE_LENGTH,
    )

    owner_id: Optional[MemberID] = Field(
        description="群主的成员 ID；没有群主时为 None",
        default=None,
    )

    visitor_permissions: List[Literal["title", "member_count"]] = Field(
        description="未入群的人凭群 ID 可以看到的字段列表",
        default_factory=list,
    )

    allow_join: bool = Field(
        description="是否允许新成员加入群组",
        default=True,
    )

    history_visible: bool = Field(
        description="新入群的人是否可以查看历史消息",
        default=False,
    )

    message_ttl: Real = Field(
        description="一条消息在服务器上的最长保留时间，单位：秒",
        default=DEFAULT_MESSAGE_TTL,
        gt=0,
        le=MAX_MESSAGE_TTL,
    )

    announcement: Optional[str] = Field(
        description="群公告；没有公告时为 None",
        default=None,
        max_length=MAX_GROUP_ANNOUNCEMENT_LENGTH,
    )

    last_active_at: float = Field(
        description="上一次群活动的时间戳，单位：秒",
        default_factory=time.time,
        ge=0,
    )

    lifetime: Real = Field(
        description="多久没有群活动后群自动解散，单位：秒",
        default=DEFAULT_GROUP_LIFETIME,
        gt=0,
        le=MAX_MESSAGE_TTL,
    )

    create_at: float = Field(
        description="群组的创建时间戳，单位：秒",
        default_factory=time.time,
        ge=0,
    )


@dataclass
class Member:
    """群成员实体。"""

    id: MemberID = Field(
        description="成员的唯一标识符（UUID）",
        default_factory=lambda: str(uuid4()),
    )

    name: str = Field(
        description="成员在群内的昵称，长度不超过 16 个字符",
        default_factory=generate_member_name,
        min_length=MIN_MEMBER_NAME_LENGTH,
        max_length=MAX_MEMBER_NAME_LENGTH,
    )

    token: IdentityToken = Field(
        description="成员的身份令牌（UUID）",
        default_factory=lambda: str(uuid4()),
        min_length=1,
    )

    group_id: GroupID = Field(
        description="该成员所处的群的 ID",
    )

    create_at: float = Field(
        description="成员入群的时间戳，单位：秒",
        default_factory=time.time,
        ge=0,
    )


@dataclass
class Message:
    """消息实体。"""

    id: MessageID = Field(
        description="消息的唯一标识符（UUID）",
        default_factory=lambda: str(uuid4()),
    )

    sender_id: MemberID = Field(
        description="消息发送者的成员 ID",
    )

    target_ids: Optional[List[MemberID]] = Field(
        description="消息接收者 ID 列表；None 表示所有成员都能看到",
        default=None,
    )

    text: str = Field(
        description="消息内容",
        default="",
    )

    create_at: float = Field(
        description="消息发出的时间戳，单位：秒",
        default_factory=time.time,
        ge=0,
    )
