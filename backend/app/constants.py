"""项目常量定义。

本模块集中存放路径、服务监听参数、数据库默认值，以及业务相关的
常量（如系统成员 ID、访客可见字段、消息保留时间上限）。
"""

from pathlib import Path
from typing import Tuple


# 项目根目录（backend 的上一级）
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent.parent

# 前端目录与构建产物
DEFAULT_FRONTEND_DIST_DIR: Path = PROJECT_ROOT / "frontend" / "dist"
DEFAULT_INDEX_PATH: Path = DEFAULT_FRONTEND_DIST_DIR / "index.html"

# 数据目录与 SQLite 数据库文件
DEFAULT_DATA_DIR: Path = PROJECT_ROOT / "backend" / "data"
DEFAULT_DB_PATH: Path = DEFAULT_DATA_DIR / "group_chat.db"

# HTTP 服务默认监听参数
DEFAULT_HOST: str = "0.0.0.0"
DEFAULT_PORT: int = 8080

# 后台清理任务运行间隔（秒）
DEFAULT_CLEANUP_INTERVAL: float = 10.0

# 全零 UUID，表示系统成员。
SYSTEM_MEMBER_ID: str = "00000000-0000-0000-0000-000000000000"

# 访客可以按群 ID 看到的字段白名单。
VISITOR_PERMISSION_FIELDS: Tuple[str, ...] = ("title", "member_count")

# 群组字段限制
MAX_GROUP_TITLE_LENGTH: int = 64
MAX_GROUP_ANNOUNCEMENT_LENGTH: int = 1024
MAX_MESSAGE_TTL: float = 3600 * 24 * 7

DEFAULT_MESSAGE_TTL: float = 3600 * 24
DEFAULT_GROUP_LIFETIME: float = 3600 * 24 * 3

# 成员昵称长度限制
MIN_MEMBER_NAME_LENGTH: int = 1
MAX_MEMBER_NAME_LENGTH: int = 16

# 消息列表分页限制
DEFAULT_MEMBER_PAGE_SIZE: int = 10
