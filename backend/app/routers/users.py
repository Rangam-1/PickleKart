from fastapi import APIRouter, Depends

from app.services.authentication import get_current_user

router = APIRouter(prefix="/api/users", tags=["Users"])

@router.get("/me")
def get_my_profile(
    current_user: dict = Depends(get_current_user)
):
    return {
        "message": "Profile retrieved successfully",
        "user": current_user
    }
