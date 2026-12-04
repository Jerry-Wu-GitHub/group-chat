"""项目全局配置。

配置项通过环境变量覆盖，未设置时回退到 :mod:`app.constants` 中的默认值。
环境变量解析失败时同样使用默认值，避免服务因配置异常无法启动。
"""

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Callable, Optional, TypeVar

from dotenv import load_dotenv

from .constants import (
    DEFAULT_CLEANUP_INTERVAL,
    DEFAULT_DB_PATH,
    DEFAULT_FRONTEND_DIST_DIR,
    DEFAULT_HOST,
    DEFAULT_INDEX_PATH,
    DEFAULT_PORT,
)


load_dotenv()

EnvValue = TypeVar("EnvValue")


def getenv(
    name: str,
    default: EnvValue,
    convert: Optional[Callable[[str], EnvValue]] = None,
) -> EnvValue:
    """读取环境变量并按需转换类型。

    Args:
        name: 环境变量名。
        default: 环境变量为空或转换失败时的回退值。
        convert: 将字符串转换为目标类型的函数。

    Returns:
        转换后的环境变量值，或回退值。
    """
    value = os.getenv(name)
    if not value:
        return default
    if convert is None:
        return value  # type: ignore[return-value]
    try:
        return convert(value)
    except Exception:
        return default


def str2path(value: str) -> Path:
    """将字符串解析为绝对路径。

    Args:
        value: 原始路径字符串。

    Returns:
        展开 ``~`` 后的绝对路径。
    """
    return Path(value).expanduser().resolve()


def str2float(value: str) -> float:
    """将字符串解析为浮点数。

    Args:
        value: 原始字符串。

    Returns:
        解析后的浮点数。

    Raises:
        ValueError: 字符串不是合法数字时抛出。
    """
    return float(value)


@dataclass(frozen=True)
class Config:
    """应用配置对象（不可变）。"""

    frontend_dist_dir: Path = field(
        default=getenv("FRONTEND_DIST_DIR", DEFAULT_FRONTEND_DIST_DIR, str2path),
        metadata={"description": "前端构建产物目录"},
    )

    index_path: Path = field(
        default=getenv("INDEX_PATH", DEFAULT_INDEX_PATH, str2path),
        metadata={"description": "前端主页文件路径"},
    )

    db_path: Path = field(
        default=getenv("DB_PATH", DEFAULT_DB_PATH, str2path),
        metadata={"description": "SQLite 数据库文件路径"},
    )

    host: str = field(
        default=getenv("HOST", DEFAULT_HOST),
        metadata={"description": "HTTP 服务监听地址"},
    )

    port: int = field(
        default=getenv("PORT", DEFAULT_PORT, int),
        metadata={"description": "HTTP 服务监听端口"},
    )

    cleanup_interval: float = field(
        default=getenv("CLEANUP_INTERVAL", DEFAULT_CLEANUP_INTERVAL, str2float),
        metadata={"description": "后台清理任务运行间隔，单位：秒"},
    )


@lru_cache(maxsize=1)
def get_config() -> Config:
    """获取全局唯一的配置对象。

    Returns:
        进程内共享的 :class:`Config` 实例。
    """
    return Config()
