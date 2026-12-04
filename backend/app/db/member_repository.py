"""群成员数据访问函数。

函数均无状态，通过第一个参数传入数据库连接。
"""

from typing import List, Optional, Tuple

import aiosqlite

from .models import Member


MEMBER_COLUMNS = "id, name, token, group_id, create_at"

CREATE_MEMBERS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS members (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    token TEXT NOT NULL UNIQUE,
    group_id TEXT NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    create_at REAL NOT NULL
)
"""


def row_to_member(row: aiosqlite.Row) -> Member:
    """将数据库行转换为 :class:`Member` 对象。

    Args:
        row: 包含 ``MEMBER_COLUMNS`` 中所有列的数据行。

    Returns:
        反序列化后的成员对象。
    """
    return Member(
        id=row["id"],
        name=row["name"],
        token=row["token"],
        group_id=row["group_id"],
        create_at=row["create_at"],
    )


async def create_members_table(connection: aiosqlite.Connection) -> None:
    """创建 ``members`` 表（若尚不存在）。

    Args:
        connection: 数据库连接。
    """
    await connection.execute(CREATE_MEMBERS_TABLE_SQL)
    await connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_members_group_id ON members(group_id)"
    )
    await connection.commit()


async def add_member(connection: aiosqlite.Connection, member: Member) -> Member:
    """写入一个新的群成员。

    Args:
        connection: 数据库连接。
        member: 待写入的成员对象。

    Returns:
        写入后的成员对象。
    """
    await connection.execute(
        f"INSERT INTO members ({MEMBER_COLUMNS}) VALUES (?, ?, ?, ?, ?)",
        (
            member.id,
            member.name,
            member.token,
            member.group_id,
            member.create_at,
        ),
    )
    await connection.commit()
    return member


async def get_member(
    connection: aiosqlite.Connection,
    member_id: str,
) -> Optional[Member]:
    """根据 ID 查找群成员。

    Args:
        connection: 数据库连接。
        member_id: 成员 ID。

    Returns:
        对应的成员对象；不存在时返回 ``None``。
    """
    cursor = await connection.execute(
        f"SELECT {MEMBER_COLUMNS} FROM members WHERE id = ?",
        (member_id,),
    )
    row = await cursor.fetchone()
    await cursor.close()
    return row_to_member(row) if row else None


async def get_member_by_token(
    connection: aiosqlite.Connection,
    token: str,
) -> Optional[Member]:
    """根据身份令牌查找群成员。

    Args:
        connection: 数据库连接。
        token: 身份令牌。

    Returns:
        对应的成员对象；不存在时返回 ``None``。
    """
    cursor = await connection.execute(
        f"SELECT {MEMBER_COLUMNS} FROM members WHERE token = ?",
        (token,),
    )
    row = await cursor.fetchone()
    await cursor.close()
    return row_to_member(row) if row else None


async def get_all_group_members(
    connection: aiosqlite.Connection,
    group_id: str,
) -> List[Member]:
    """读取一个群组内的所有成员（按入群时间升序）。

    Args:
        connection: 数据库连接。
        group_id: 群组 ID。

    Returns:
        成员对象列表。
    """
    cursor = await connection.execute(
        f"SELECT {MEMBER_COLUMNS} FROM members WHERE group_id = ? "
        "ORDER BY create_at ASC, id ASC",
        (group_id,),
    )
    rows = await cursor.fetchall()
    await cursor.close()
    return [row_to_member(row) for row in rows]


async def get_group_members_page(
    connection: aiosqlite.Connection,
    group_id: str,
    page: int,
    page_size: int,
) -> Tuple[List[Member], int]:
    """分页读取一个群组内的成员。

    Args:
        connection: 数据库连接。
        group_id: 群组 ID。
        page: 分页序号（从 1 开始）。
        page_size: 每页大小。

    Returns:
        ``(当前页成员列表, 成员总数)``。
    """
    count_cursor = await connection.execute(
        "SELECT COUNT(*) AS total FROM members WHERE group_id = ?",
        (group_id,),
    )
    count_row = await count_cursor.fetchone()
    await count_cursor.close()
    total = int(count_row["total"]) if count_row else 0

    offset = max(page - 1, 0) * page_size
    cursor = await connection.execute(
        f"SELECT {MEMBER_COLUMNS} FROM members WHERE group_id = ? "
        "ORDER BY create_at ASC, id ASC LIMIT ? OFFSET ?",
        (group_id, page_size, offset),
    )
    rows = await cursor.fetchall()
    await cursor.close()
    return [row_to_member(row) for row in rows], total


async def count_group_members(
    connection: aiosqlite.Connection,
    group_id: str,
) -> int:
    """统计一个群组内的成员数量。

    Args:
        connection: 数据库连接。
        group_id: 群组 ID。

    Returns:
        成员数量。
    """
    cursor = await connection.execute(
        "SELECT COUNT(*) AS total FROM members WHERE group_id = ?",
        (group_id,),
    )
    row = await cursor.fetchone()
    await cursor.close()
    return int(row["total"]) if row else 0


async def get_random_group_member(
    connection: aiosqlite.Connection,
    group_id: str,
) -> Optional[Member]:
    """随机读取群组内的一位成员。

    Args:
        connection: 数据库连接。
        group_id: 群组 ID。

    Returns:
        随机成员对象；群内没有成员时返回 ``None``。
    """
    cursor = await connection.execute(
        f"SELECT {MEMBER_COLUMNS} FROM members WHERE group_id = ? "
        "ORDER BY RANDOM() LIMIT 1",
        (group_id,),
    )
    row = await cursor.fetchone()
    await cursor.close()
    return row_to_member(row) if row else None


async def update_member_name(
    connection: aiosqlite.Connection,
    member_id: str,
    name: str,
) -> Optional[Member]:
    """修改成员昵称。

    Args:
        connection: 数据库连接。
        member_id: 成员 ID。
        name: 新昵称。

    Returns:
        更新后的成员对象；成员不存在时返回 ``None``。
    """
    await connection.execute(
        "UPDATE members SET name = ? WHERE id = ?",
        (name, member_id),
    )
    await connection.commit()
    return await get_member(connection, member_id)


async def delete_member(
    connection: aiosqlite.Connection,
    member_id: str,
) -> bool:
    """删除一个群成员。

    Args:
        connection: 数据库连接。
        member_id: 成员 ID。

    Returns:
        是否确实删除了数据。
    """
    cursor = await connection.execute(
        "DELETE FROM members WHERE id = ?",
        (member_id,),
    )
    await connection.commit()
    return cursor.rowcount > 0


async def delete_group_members(
    connection: aiosqlite.Connection,
    group_id: str,
) -> int:
    """删除一个群组内的所有成员。

    Args:
        connection: 数据库连接。
        group_id: 群组 ID。

    Returns:
        删除的成员数量。
    """
    cursor = await connection.execute(
        "DELETE FROM members WHERE group_id = ?",
        (group_id,),
    )
    await connection.commit()
    return cursor.rowcount
