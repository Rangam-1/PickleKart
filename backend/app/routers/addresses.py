from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db
from app.schemas.address import AddressCreate
from app.services.authentication import get_current_user

router = APIRouter(prefix="/api/addresses", tags=["Addresses"])


@router.post("/", status_code=201)
def create_address(
    address: AddressCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    result = db.execute(
        text("""
            INSERT INTO addresses
            (user_id, full_name, phone, address_line, city, state, postal_code)
            VALUES
            (:user_id, :full_name, :phone, :address_line, :city, :state, :postal_code)
        """),
        {
            "user_id": current_user["id"],
            "full_name": address.full_name,
            "phone": address.phone,
            "address_line": address.address_line,
            "city": address.city,
            "state": address.state,
            "postal_code": address.postal_code
        }
    )
    db.commit()

    return {
        "message": "Address added successfully",
        "address_id": result.lastrowid
    }


@router.get("/")
def get_addresses(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    rows = db.execute(
        text("""
            SELECT id, full_name, phone, address_line, city, state, postal_code
            FROM addresses
            WHERE user_id = :user_id
            ORDER BY id DESC
        """),
        {"user_id": current_user["id"]}
    ).mappings().all()

    return {"total": len(rows), "addresses": [dict(row) for row in rows]}
