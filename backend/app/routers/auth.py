from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db
from app.schemas.user import UserRegister
from app.services.security import hash_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

@router.post("/register", status_code=201)
def register_user(
    user: UserRegister,
    db: Session = Depends(get_db)
):
    existing_user = db.execute(
        text("SELECT id FROM users WHERE email = :email"),
        {"email": user.email}
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email is already registered"
        )

    hashed_password = hash_password(user.password)

    result = db.execute(
        text("""
            INSERT INTO users (name, email, password_hash, phone, role)
            VALUES (:name, :email, :password_hash, :phone, 'CUSTOMER')
        """),
        {
            "name": user.name,
            "email": user.email,
            "password_hash": hashed_password,
            "phone": user.phone
        }
    )

    db.commit()

    return {
        "message": "Customer registered successfully",
        "user_id": result.lastrowid,
        "name": user.name,
        "email": user.email,
        "role": "CUSTOMER"
    }

from app.schemas.user import UserLogin
from app.services.security import verify_password
from app.services.token import create_access_token

@router.post("/login")
def login_user(
    user: UserLogin,
    db: Session = Depends(get_db)
):
    db_user = db.execute(
        text("""
            SELECT id, name, email, password_hash, role
            FROM users
            WHERE email = :email
        """),
        {"email": user.email}
    ).mappings().first()

    if not db_user or not verify_password(
        user.password,
        db_user["password_hash"]
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    access_token = create_access_token(
        user_id=db_user["id"],
        role=db_user["role"]
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": 1800,
        "user": {
            "id": db_user["id"],
            "name": db_user["name"],
            "email": db_user["email"],
            "role": db_user["role"]
        }
    }
