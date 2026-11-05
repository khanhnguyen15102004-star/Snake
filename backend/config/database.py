import os

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient


# ========================================
# PROJECT ROOT
# ========================================
PROJECT_ROOT = os.path.dirname(
    os.path.dirname(
        os.path.dirname(
            os.path.abspath(__file__)
        )
    )
)


# ========================================
# LOAD .ENV
# ========================================
ENV_PATH = os.path.join(
    PROJECT_ROOT,
    "backend",
    ".env"
)

load_dotenv(ENV_PATH)


# ========================================
# ENV VARIABLES
# ========================================
MONGO_URI = os.getenv("MONGO_URI")
DATABASE_NAME = os.getenv("DATABASE_NAME")


# ========================================
# CHECK ENV
# ========================================
if not MONGO_URI:
    raise ValueError(
        f"MONGO_URI chưa được thiết lập.\n"
        f"Kiểm tra file: {ENV_PATH}"
    )

if not DATABASE_NAME:
    raise ValueError(
        f"DATABASE_NAME chưa được thiết lập.\n"
        f"Kiểm tra file: {ENV_PATH}"
    )


# ========================================
# MONGODB CONNECTION
# ========================================
try:
    client = AsyncIOMotorClient(
        MONGO_URI,
        serverSelectionTimeoutMS=10000,
        connectTimeoutMS=10000,
        socketTimeoutMS=20000,
        tls=True,
    )

    db = client[DATABASE_NAME]

    print("MongoDB client created successfully")

except Exception as e:
    print("MongoDB client creation failed")
    print(e)
    raise


# ========================================
# REAL CONNECTION TEST
# ========================================
async def test_mongodb_connection():
    try:
        await client.admin.command("ping")

        print("MongoDB connection: Successfully")
        print(f"MongoDB database: {DATABASE_NAME}")

        return True

    except Exception as e:
        print("MongoDB connection: FAILED")
        print(f"Error: {e}")

        return False