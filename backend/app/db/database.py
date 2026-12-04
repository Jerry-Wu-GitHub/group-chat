"""SQLite 数据库访问门面。

:class:`Database` 维护单个异步连接，并把对群组、成员、消息的操作
委托给对应的 repository 模块。全局唯一实例通过
:func:`app.common.get_database` 获取。
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import aiosqlite

from . import group_repository, member_repository, message_repository
from .models import Group, Member, Message


class Database:
    """SQLite 数据库异步访问门面。"""

    def __init__(self, path: Path):
        """初始化数据库门面。

        Args:
            path: SQLite 数据库文件路径。
        """
        self._path = Path(path)
        self._connection: Optional[aiosqlite.Connection] = None

    @property
    def path(self) -> Path:
        """数据库文件路径。"""
        return self._path

    @property
    def connection(self) -> aiosqlite.Connection:
        """当前数据库连接。

        Raises:
            RuntimeError: 数据库尚未初始化时抛出。
        """
        if self._connection is None:
            raise RuntimeError("数据库尚未初始化，请先调用 initialize()。")
        return self._connection

    async def initialize(self) -> None:
        """建立连接并创建所需数据表。重复调用是安全的。"""
        if self._connection is not None:
            return

        self._path.parent.mkdir(parents=True, exist_ok=True)
        connection = await aiosqlite.connect(self._path)
        connection.row_factory = aiosqlite.Row
        await connection.execute("PRAGMA foreign_keys = ON")
        self._connection = connection

        await group_repository.create_groups_table(connection)
        await member_repository.create_members_table(connection)
        await message_repository.create_messages_table(connection)

    async def close(self) -> None:
        """关闭数据库连接。未初始化时不做任何操作。"""
        if self._connection is None:
            return
        await self._connection.close()
        self._connection = None

    # ==== 群组 ====

    async def add_group(self, group: Group) -> Group:
        """写入新群组。"""
        return await group_repository.add_group(self.connection, group)

    async def get_group(self, group_id: str) -> Optional[Group]:
        """按 ID 查找群组。"""
        return await group_repository.get_group(self.connection, group_id)

    async def get_all_groups(self) -> List[Group]:
        """读取所有群组。"""
        return await group_repository.get_all_groups(self.connection)

    async def update_group_fields(
        self,
        group_id: str,
        fields: Dict[str, Any],
    ) -> Optional[Group]:
        """更新群组字段。"""
        return await group_repository.update_group_fields(
            self.connection, group_id, fields
        )

    async def update_group_last_active(
        self,
        group_id: str,
        timestamp: float,
    ) -> bool:
        """更新群组最近活动时间。"""
        return await group_repository.update_last_active(
            self.connection, group_id, timestamp
        )

    async def delete_group(self, group_id: str) -> bool:
        """删除群组本身。"""
        return await group_repository.delete_group(self.connection, group_id)

    # ==== 成员 ====

    async def add_member(self, member: Member) -> Member:
        """写入新成员。"""
        return await member_repository.add_member(self.connection, member)

    async def get_member(self, member_id: str) -> Optional[Member]:
        """按 ID 查找成员。"""
        return await member_repository.get_member(self.connection, member_id)

    async def get_member_by_token(self, token: str) -> Optional[Member]:
        """按身份令牌查找成员。"""
        return await member_repository.get_member_by_token(self.connection, token)

    async def get_all_group_members(self, group_id: str) -> List[Member]:
        """读取群组内所有成员。"""
        return await member_repository.get_all_group_members(self.connection, group_id)

    async def get_group_members_page(
        self,
        group_id: str,
        page: int,
        page_size: int,
    ) -> Tuple[List[Member], int]:
        """分页读取群组成员。"""
        return await member_repository.get_group_members_page(
            self.connection, group_id, page, page_size
        )

    async def count_group_members(self, group_id: str) -> int:
        """统计群组成员数量。"""
        return await member_repository.count_group_members(self.connection, group_id)

    async def get_random_group_member(self, group_id: str) -> Optional[Member]:
        """随机读取一位群成员。"""
        return await member_repository.get_random_group_member(
            self.connection, group_id
        )

    async def update_member_name(self, member_id: str, name: str) -> Optional[Member]:
        """修改成员昵称。"""
        return await member_repository.update_member_name(
            self.connection, member_id, name
        )

    async def delete_member(self, member_id: str) -> bool:
        """删除成员。"""
        return await member_repository.delete_member(self.connection, member_id)

    async def delete_group_members(self, group_id: str) -> int:
        """删除群组内所有成员。"""
        return await member_repository.delete_group_members(self.connection, group_id)

    # ==== 消息 ====

    async def add_message(self, group_id: str, message: Message) -> Message:
        """写入新消息。"""
        return await message_repository.add_message(
            self.connection, group_id, message
        )

    async def get_message(self, message_id: str) -> Optional[Message]:
        """按 ID 查找消息。"""
        return await message_repository.get_message(self.connection, message_id)

    async def get_message_with_group(
        self,
        message_id: str,
    ) -> Optional[Tuple[Message, str]]:
        """按 ID 查找消息并返回所属群组 ID。"""
        return await message_repository.get_message_with_group(
            self.connection, message_id
        )

    async def delete_message(self, message_id: str) -> bool:
        """删除消息。"""
        return await message_repository.delete_message(self.connection, message_id)

    async def delete_group_messages(self, group_id: str) -> int:
        """删除群组内所有消息。"""
        return await message_repository.delete_group_messages(
            self.connection, group_id
        )

    async def delete_expired_messages(
        self,
        group_id: str,
        cutoff_timestamp: float,
    ) -> int:
        """删除群组内过期消息。"""
        return await message_repository.delete_expired_messages(
            self.connection, group_id, cutoff_timestamp
        )

    async def query_message_ids(self, **kwargs: Any) -> Tuple[List[str], int]:
        """按条件查询成员可见的消息 ID。"""
        return await message_repository.query_message_ids(
            self.connection, **kwargs
        )
