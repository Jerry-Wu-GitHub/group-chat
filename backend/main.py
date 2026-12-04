"""应用入口。"""

from fastapi import FastAPI

from app import get_router, lifespan
from app.common import get_config


app = FastAPI(title="Anonymous Group Chat", lifespan=lifespan)
app.include_router(get_router())


if __name__ == "__main__":
    import uvicorn

    config = get_config()
    uvicorn.run(app, host=config.host, port=config.port)
