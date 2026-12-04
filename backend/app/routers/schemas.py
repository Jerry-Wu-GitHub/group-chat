"""API 请求与响应数据模型。

请求模型接受小驼峰与蛇形两种命名；响应统一使用蛇形字段名，以便与
任务书中的字段名保持一致。
"""

from typing import Any, Generic, List, Literal, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from ..constants import (
    MAX_GROUP_ANNOUNCEMENT_LENGTH,
    MAX_GROUP_TITLE_LENGTH,
    MAX_MEMBER_NAME_LENGTH,
    MIN_MEMBER_NAME_LENGTH,
)
from ..db import Group, Member, Message


class BaseSchema(BaseModel):
    """所有业务 Schema 的公共基类，统一驼峰转换与全局规则。"""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
    )


Data = TypeVar("Data")


class ApiResponse(BaseSchema, Generic[Data]):
    """统一响应外壳模型。"""

    data: Optional[Data] = Field(
        description="业务数据",
        default=None,
    )

    meta: Optional[dict[str, Any]] = Field(
        description="元数据",
        default=None,
    )


VisitorPermission = Literal["title", "member_count"]


class GroupCreateRequest(BaseSchema):
    """创建群组的请求体。"""

    title: str = Field(
        description="群名，长度不超过 64 个字符",
        default="New Group",
        max_length=MAX_GROUP_TITLE_LENGTH,
    )

    visitor_permissions: List[VisitorPermission] = Field(
        description="未入群的人凭群 ID 可以看到的字段",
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

    message_ttl: float = Field(
        description="消息最长保留时间，单位：秒",
        default=3600 * 24,
        gt=0,
        le=3600 * 24 * 7,
    )

    announcement: Optional[str] = Field(
        description="群公告，长度不超过 1024 个字符",
        default=None,
        max_length=MAX_GROUP_ANNOUNCEMENT_LENGTH,
    )

    lifetime: float = Field(
        description="多久没有群活动后自动解散，单位：秒",
        default=3600 * 24 * 3,
        gt=0,
        le=3600 * 24 * 7,
    )


class GroupUpdateRequest(BaseSchema):
    """修改群组设置的请求体。

    只有实际出现在请求体中的字段才会被修改；显式传入 ``null`` 的
    非公告字段会被视为非法输入。
    """

    title: Optional[str] = Field(
        description="群名，长度不超过 64 个字符",
        default=None,
        max_length=MAX_GROUP_TITLE_LENGTH,
    )

    owner_id: Optional[str] = Field(
        description="新的群主成员 ID，用于转让群主",
        default=None,
    )

    visitor_permissions: Optional[List[VisitorPermission]] = Field(
        description="未入群的人凭群 ID 可以看到的字段",
        default=None,
    )

    allow_join: Optional[bool] = Field(
        description="是否允许新成员加入群组",
        default=None,
    )

    history_visible: Optional[bool] = Field(
        description="新入群的人是否可以查看历史消息",
        default=None,
    )

    message_ttl: Optional[float] = Field(
        description="消息最长保留时间，单位：秒",
        default=None,
        gt=0,
        le=3600 * 24 * 7,
    )

    announcement: Optional[str] = Field(
        description="群公告，长度不超过 1024 个字符",
        default=None,
        max_length=MAX_GROUP_ANNOUNCEMENT_LENGTH,
    )

    lifetime: Optional[float] = Field(
        description="多久没有群活动后自动解散，单位：秒",
        default=None,
        gt=0,
        le=3600 * 24 * 7,
    )


class MemberCreateRequest(BaseSchema):
    """加入群组的请求体。"""

    name: Optional[str] = Field(
        description="成员昵称，长度 1 到 16 个字符",
        default=None,
        min_length=MIN_MEMBER_NAME_LENGTH,
        max_length=MAX_MEMBER_NAME_LENGTH,
    )


class MemberUpdateRequest(BaseSchema):
    """修改群成员信息的请求体（目前仅支持昵称）。"""

    name: str = Field(
        description="成员昵称，长度 1 到 16 个字符",
        min_length=MIN_MEMBER_NAME_LENGTH,
        max_length=MAX_MEMBER_NAME_LENGTH,
    )


class MessageCreateRequest(BaseSchema):
    """发送消息的请求体。"""

    target_ids: Optional[List[str]] = Field(
        description="消息接收者 ID 列表；None 表示所有成员都能看到",
        default=None,
    )

    text: str = Field(
        description="消息内容",
        default="",
    )


class GroupSchema(BaseSchema):
    """群组的完整响应模型。"""

    id: str = Field(description="群组唯一标识符")
    title: str = Field(description="群名")
    owner_id: Optional[str] = Field(description="群主的成员 ID")
    visitor_permissions: List[str] = Field(description="访客可见字段列表")
    allow_join: bool = Field(description="是否允许新人加入")
    history_visible: bool = Field(description="历史消息是否对新成员可见")
    message_ttl: float = Field(description="消息保留时间，单位：秒")
    announcement: Optional[str] = Field(description="群公告")
    last_active_at: float = Field(description="最近活动时间戳，单位：秒")
    lifetime: float = Field(description="群组无活动自动解散时间，单位：秒")
    create_at: float = Field(description="创建时间戳，单位：秒")

    @classmethod
    def from_group(cls, group: Group) -> "GroupSchema":
        """将群组实体转换为响应模型。

        Args:
            group: 群组实体。

        Returns:
            对应的响应模型。
        """
        return cls(
            id=group.id,
            title=group.title,
            owner_id=group.owner_id,
            visitor_permissions=group.visitor_permissions,
            allow_join=group.allow_join,
            history_visible=group.history_visible,
            message_ttl=group.message_ttl,
            announcement=group.announcement,
            last_active_at=group.last_active_at,
            lifetime=group.lifetime,
            create_at=group.create_at,
        )


class MemberSchema(BaseSchema):
    """群成员的完整响应模型（包含身份令牌）。"""

    id: str = Field(description="成员唯一标识符")
    name: str = Field(description="成员昵称")
    token: str = Field(description="成员身份令牌")
    group_id: str = Field(description="成员所属群组 ID")
    create_at: float = Field(description="入群时间戳，单位：秒")

    @classmethod
    def from_member(cls, member: Member) -> "MemberSchema":
        """将成员实体转换为响应模型。

        Args:
            member: 成员实体。

        Returns:
            对应的响应模型。
        """
        return cls(
            id=member.id,
            name=member.name,
            token=member.token,
            group_id=member.group_id,
            create_at=member.create_at,
        )


class PublicMemberSchema(BaseSchema):
    """其他成员可见的成员信息响应模型（不包含身份令牌）。"""

    id: str = Field(description="成员唯一标识符")
    name: str = Field(description="成员昵称")
    group_id: str = Field(description="成员所属群组 ID")
    create_at: float = Field(description="入群时间戳，单位：秒")

    @classmethod
    def from_member(cls, member: Member) -> "PublicMemberSchema":
        """将成员实体转换为公开响应模型。

        Args:
            member: 成员实体。

        Returns:
            对应的响应模型。
        """
        return cls(
            id=member.id,
            name=member.name,
            group_id=member.group_id,
            create_at=member.create_at,
        )


class MessageSchema(BaseSchema):
    """消息的完整响应模型。"""

    id: str = Field(description="消息唯一标识符")
    sender_id: str = Field(description="发送者成员 ID")
    target_ids: Optional[List[str]] = Field(description="消息接收者 ID 列表")
    text: str = Field(description="消息内容")
    create_at: float = Field(description="发送时间戳，单位：秒")

    @classmethod
    def from_message(cls, message: Message) -> "MessageSchema":
        """将消息实体转换为响应模型。

        Args:
            message: 消息实体。

        Returns:
            对应的响应模型。
        """
        return cls(
            id=message.id,
            sender_id=message.sender_id,
            target_ids=message.target_ids,
            text=message.text,
            create_at=message.create_at,
        )


class PublicMessageSchema(BaseSchema):
    """发送者以外成员可见的消息响应模型（不包含接收者列表）。"""

    id: str = Field(description="消息唯一标识符")
    sender_id: str = Field(description="发送者成员 ID")
    text: str = Field(description="消息内容")
    create_at: float = Field(description="发送时间戳，单位：秒")

    @classmethod
    def from_message(cls, message: Message) -> "PublicMessageSchema":
        """将消息实体转换为公开响应模型。

        Args:
            message: 消息实体。

        Returns:
            对应的响应模型。
        """
        return cls(
            id=message.id,
            sender_id=message.sender_id,
            text=message.text,
            create_at=message.create_at,
        )


__all__ = [
    "ApiResponse",
    "BaseSchema",
    "GroupCreateRequest",
    "GroupSchema",
    "GroupUpdateRequest",
    "MemberCreateRequest",
    "MemberSchema",
    "MemberUpdateRequest",
    "MessageCreateRequest",
    "MessageSchema",
    "PublicMemberSchema",
    "PublicMessageSchema",
]
