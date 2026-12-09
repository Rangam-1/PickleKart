from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import text
from decimal import Decimal

from app.database import get_db
from app.services.authentication import get_current_user

router = APIRouter(prefix="/api/orders", tags=["Orders"])


class CheckoutRequest(BaseModel):
    address_id: int = Field(gt=0)


@router.post("/checkout", status_code=201)
def checkout(
    request: CheckoutRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        address = db.execute(
            text("""
                SELECT id FROM addresses
                WHERE id = :address_id AND user_id = :user_id
            """),
            {
                "address_id": request.address_id,
                "user_id": current_user["id"]
            }
        ).first()

        if not address:
            raise HTTPException(
                status_code=404,
                detail="Delivery address not found"
            )

        cart = db.execute(
            text("SELECT id FROM carts WHERE user_id = :user_id"),
            {"user_id": current_user["id"]}
        ).first()

        if not cart:
            raise HTTPException(status_code=400, detail="Cart is empty")

        cart_items = db.execute(
            text("""
                SELECT ci.product_id, ci.quantity,
                       p.name, p.price, p.is_active
                FROM cart_items ci
                JOIN products p ON p.id = ci.product_id
                WHERE ci.cart_id = :cart_id
                ORDER BY ci.product_id
            """),
            {"cart_id": cart.id}
        ).mappings().all()

        if not cart_items:
            raise HTTPException(status_code=400, detail="Cart is empty")

        total_amount = Decimal("0.00")
        validated_items = []

        for item in cart_items:
            if not item["is_active"]:
                raise HTTPException(
                    status_code=400,
                    detail=f"{item['name']} is no longer available"
                )

            stock = db.execute(
                text("""
                    SELECT stock_quantity
                    FROM inventory
                    WHERE product_id = :product_id
                    FOR UPDATE
                """),
                {"product_id": item["product_id"]}
            ).mappings().first()

            if not stock or stock["stock_quantity"] < item["quantity"]:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient stock for {item['name']}"
                )

            price = Decimal(str(item["price"]))
            quantity = item["quantity"]
            subtotal = price * quantity
            total_amount += subtotal

            validated_items.append({
                "product_id": item["product_id"],
                "product_name": item["name"],
                "quantity": quantity,
                "unit_price": price,
                "subtotal": subtotal
            })

        order_result = db.execute(
            text("""
                INSERT INTO orders
                (user_id, address_id, total_amount,
                 order_status, payment_status)
                VALUES
                (:user_id, :address_id, :total_amount,
                 'CONFIRMED', 'PAID')
            """),
            {
                "user_id": current_user["id"],
                "address_id": request.address_id,
                "total_amount": total_amount
            }
        )

        order_id = order_result.lastrowid

        for item in validated_items:
            db.execute(
                text("""
                    INSERT INTO order_items
                    (order_id, product_id, product_name,
                     quantity, unit_price, subtotal)
                    VALUES
                    (:order_id, :product_id, :product_name,
                     :quantity, :unit_price, :subtotal)
                """),
                {
                    "order_id": order_id,
                    **item
                }
            )

            db.execute(
                text("""
                    UPDATE inventory
                    SET stock_quantity = stock_quantity - :quantity
                    WHERE product_id = :product_id
                """),
                {
                    "quantity": item["quantity"],
                    "product_id": item["product_id"]
                }
            )

        db.execute(
            text("DELETE FROM cart_items WHERE cart_id = :cart_id"),
            {"cart_id": cart.id}
        )

        db.commit()

        return {
            "message": "Order placed successfully",
            "order_id": order_id,
            "order_status": "CONFIRMED",
            "payment_status": "PAID",
            "payment_note": "Payment simulated for this project",
            "total_amount": float(total_amount),
            "items": [
                {
                    "product_name": item["product_name"],
                    "quantity": item["quantity"],
                    "unit_price": float(item["unit_price"]),
                    "subtotal": float(item["subtotal"])
                }
                for item in validated_items
            ]
        }

    except Exception:
        db.rollback()
        raise


@router.get("/")
def get_order_history(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    rows = db.execute(
        text("""
            SELECT id, address_id, total_amount,
                   order_status, payment_status, created_at
            FROM orders
            WHERE user_id = :user_id
            ORDER BY created_at DESC
        """),
        {"user_id": current_user["id"]}
    ).mappings().all()

    return {
        "total_orders": len(rows),
        "orders": [dict(row) for row in rows]
    }


@router.get("/{order_id}")
def get_order_details(
    order_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    order = db.execute(
        text("""
            SELECT id, address_id, total_amount,
                   order_status, payment_status, created_at
            FROM orders
            WHERE id = :order_id AND user_id = :user_id
        """),
        {
            "order_id": order_id,
            "user_id": current_user["id"]
        }
    ).mappings().first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    items = db.execute(
        text("""
            SELECT product_id, product_name,
                   quantity, unit_price, subtotal
            FROM order_items
            WHERE order_id = :order_id
        """),
        {"order_id": order_id}
    ).mappings().all()

    address = db.execute(
        text("""
            SELECT full_name, phone, address_line, city, state, postal_code
            FROM addresses
            WHERE id = :address_id AND user_id = :user_id
        """),
        {
            "address_id": order["address_id"],
            "user_id": current_user["id"]
        }
    ).mappings().first()

    return {
        "order": dict(order),
        "items": [dict(item) for item in items],
        "address": dict(address) if address else None
    }
