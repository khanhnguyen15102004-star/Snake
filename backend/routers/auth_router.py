
from fastapi import (
    APIRouter,
    HTTPException,
    status,
    Response,
    Depends,
)

from backend.pydantics.user import (
    UserLogin,
    UserRegister,
    UserUpdatePassword,
)

from backend.pydantics.token import AccessToken
from backend.services.AuthService import AuthService
from backend.services.UserService import UserService

from typing import Annotated


app_router = APIRouter()


# =========================
# LOGIN
# =========================
@app_router.post("/login", status_code=status.HTTP_200_OK)
async def login(
    user: UserLogin,
    response: Response
):
    try:
        token = await AuthService.get_token(
            user.email,
            user.password
        )

        response.set_cookie(
            key="access_token",
            value=token.access_token,
            httponly=True
        )

        response.set_cookie(
            key="refresh_token",
            value=token.refresh_token,
            httponly=True
        )

        return {
            "message": "Login successful",
            "access_token": token.access_token,
            "refresh_token": token.refresh_token
        }

    except HTTPException as e:
        raise e

    except Exception as e:
        # Tạm thời trả lỗi thật để debug
        print("LOGIN ERROR:", repr(e))

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


# =========================
# REGISTER
# =========================
@app_router.post(
    "/register",
    status_code=status.HTTP_201_CREATED
)
async def register(user: UserRegister):
    try:
        await AuthService.register_user(
            user.email,
            user.password
        )

        return {
            "message": "User registered successfully"
        }

    except HTTPException as e:
        raise e

    except Exception as e:
        print("REGISTER ERROR:", repr(e))

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


# =========================
# LOGOUT
# =========================
@app_router.post(
    "/logout",
    status_code=status.HTTP_200_OK
)
async def logout(
    response: Response,
    token: Annotated[
        str,
        Depends(AuthService.verify_refresh_token)
    ]
):
    response.delete_cookie(
        key="access_token"
    )

    response.delete_cookie(
        key="refresh_token"
    )

    return {
        "message": "Logout successful"
    }


# =========================
# UPDATE PASSWORD
# =========================
@app_router.post(
    "/update-password",
    status_code=status.HTTP_201_CREATED
)
async def update_password(
    payload: UserUpdatePassword,
    current_user: Annotated[
        dict,
        Depends(UserService.get_current_user)
    ]
):
    try:
        await AuthService.update_password(
            current_user,
            payload.old_password,
            payload.new_password
        )

        return {
            "message": "Your password has been updated successfully!"
        }

    except HTTPException as e:
        raise e

    except Exception as e:
        print("UPDATE PASSWORD ERROR:", repr(e))

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


# =========================
# REFRESH TOKEN
# =========================
@app_router.post(
    "/refresh-token",
    status_code=status.HTTP_200_OK
)
async def get_new_access_token(
    response: Response,
    token: Annotated[
        AccessToken,
        Depends(AuthService.get_access_token)
    ]
):
    response.set_cookie(
        key="access_token",
        value=token.access_token,
        httponly=True
    )

    return {
        "message": "Access token refreshed",
        "access_token": token.access_token
    }


# =========================
# GET CHAT HISTORY
# =========================
@app_router.get(
    "/show_history",
    status_code=status.HTTP_200_OK
)
async def get_history(
    current_user: Annotated[
        dict,
        Depends(UserService.get_current_user)
    ]
):
    user_id = current_user["_id"]

    try:
        history = await AuthService.get_history(
            user_id
        )

        return {
            "message": "History retrieved successfully",
            "history": history
        }

    except HTTPException as e:
        raise e

    except Exception as e:
        print("GET HISTORY ERROR:", repr(e))

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


# =========================
# GET CHAT HISTORY DETAIL
# =========================
@app_router.get(
    "/show_history_detail",
    status_code=status.HTTP_200_OK
)
async def get_history_detail(
    current_user: Annotated[
        dict,
        Depends(UserService.get_current_user)
    ],
    chat_id: str
):
    user_id = current_user["_id"]

    try:
        history_detail = await AuthService.get_history_detail(
            user_id,
            chat_id
        )

        return {
            "message": "History retrieved successfully",
            "history": history_detail
        }

    except HTTPException as e:
        raise e

    except Exception as e:
        print("GET HISTORY DETAIL ERROR:", repr(e))

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

