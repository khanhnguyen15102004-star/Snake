
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.config.database import test_mongodb_connection

from backend.routers.auth_router import app_router as auth_router
from backend.routers.chat_router import app_router as chat_router
from backend.routers.user_router import app_router as user_router
from backend.routers.history_pre_router import app_router as history_pre_router


# ========================================
# FASTAPI APP
# ========================================
app = FastAPI()


# ========================================
# STARTUP
# ========================================
@app.on_event("startup")
async def startup_event():
    await test_mongodb_connection()


# ========================================
# STATIC FILES
# ========================================
app.mount(
    "/static",
    StaticFiles(directory="static"),
    name="static"
)


# ========================================
# CORS
# ========================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ========================================
# ROUTERS
# ========================================
app.include_router(
    auth_router,
    prefix="/auth",
    tags=["auth"]
)

app.include_router(
    user_router,
    prefix="/user",
    tags=["user"]
)

app.include_router(
    chat_router,
    prefix="/chat",
    tags=["chat"]
)

app.include_router(
    history_pre_router,
    prefix="/history_pre",
    tags=["history_pre"]
)
