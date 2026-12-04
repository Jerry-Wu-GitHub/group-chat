"""全局单例对象。"""

from functools import lru_cache

from .config import Config, get_config
from .db import Database


@lru_cache(maxsize=1)
def get_database() -> Database:
    """获取全局唯一的 :class:`Database` 实例。

    Returns:
        进程内共享的数据库门面。
    """
    return Database(get_config().db_path)


__all__ = ["Config", "get_config", "get_database"]
