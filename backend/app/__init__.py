"""群聊后端应用包。"""

from .routers import get_router, lifespan


__all__ = ["get_router", "lifespan"]
