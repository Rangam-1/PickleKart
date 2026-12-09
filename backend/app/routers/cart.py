from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db
from app.services.authentication import get_current_user

router = APIRouter(prefix="/api/cart", tags=["Cart"])


class CartItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=100)


class CartItemUpdate(BaseModel):
    quantity: int = Field(gt=0, le=100)


def get_or_create_cart(db, user_id):
    cart = db.execute(
        text("SELECT id FROM carts WHERE user_id = :user_id"),
        {"user_id": user_id}
    ).first()

    if cart:
        return cart.id

    result = db.execute(
        text("INSERT INTO carts (user_id) VALUES (:user_id)"),
        {"user_id": user_id}
    )
    db.commit()
    return result.lastrowid


@router.get("/")
def get_cart(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    cart_id = get_or_create_cart(db, current_user["id"])

    rows = db.execute(
        text("""
            SELECT ci.id AS cart_item_id, p.id AS product_id,
                   p.name, p.sku, p.price, ci.quantity,
                   i.stock_quantity,
                   (p.price * ci.quantity) AS subtotal
            FROM cart_items ci
            JOIN products p ON p.id = ci.product_id
            JOIN inventory i ON i.product_id = p.id
            WHERE ci.cart_id = :cart_id
            ORDER BY ci.id DESC
        """),
        {"cart_id": cart_id}
    ).mappings().all()

    items = [dict(row) for row in rows]
    total = sum(float(item["subtotal"]) for item in items)

    return {
        "cart_id": cart_id,
        "total_items": sum(item["quantity"] for item in items),
        "total_amount": round(total, 2),
        "items": items
    }


@router.post("/items", status_code=201)
def add_to_cart(
    item: CartItemCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        product = db.execute(
            text("""
                SELECT p.id, p.name, p.is_active, p.price,
                       i.stock_quantity
                FROM products p
                JOIN inventory i ON i.product_id = p.id
                WHERE p.id = :product_id
            """),
            {"product_id": item.product_id}
        ).mappings().first()

        if not product or not product["is_active"]:
            raise HTTPException(status_code=404, detail="Product not found or inactive")

        cart_id = get_or_create_cart(db, current_user["id"])

        existing = db.execute(
            text("""
                SELECT id, quantity FROM cart_items
                WHERE cart_id = :cart_id AND product_id = :product_id
            """),
            {"cart_id": cart_id, "product_id": item.product_id}
        ).mappings().first()

        new_quantity = item.quantity + (existing["quantity"] if existing else 0)

        if new_quantity > product["stock_quantity"]:
            raise HTTPException(
                status_code=400,
                detail=f"Only {product['stock_quantity']} units available"
            )

        if existing:
            db.execute(
                text("""
                    UPDATE cart_items SET quantity = :quantity
                    WHERE id = :item_id
                """),
                {"quantity": new_quantity, "item_id": existing["id"]}
            )
        else:
            db.execute(
                text("""
                    INSERT INTO cart_items (cart_id, product_id, quantity)
                    VALUES (:cart_id, :product_id, :quantity)
                """),
                {
                    "cart_id": cart_id,
                    "product_id": item.product_id,
                    "quantity": item.quantity
                }
            )

        db.commit()

        return {
            "message": "Product added to cart",
            "product": product["name"],
            "quantity": new_quantity
        }

    except Exception:
        db.rollback()
        raise


@router.put("/items/{item_id}")
def update_cart_item(
    item_id: int,
    item: CartItemUpdate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        row = db.execute(
            text("""
                SELECT ci.id, ci.product_id, ci.quantity,
                       i.stock_quantity
                FROM cart_items ci
                JOIN carts c ON c.id = ci.cart_id
                JOIN inventory i ON i.product_id = ci.product_id
                WHERE ci.id = :item_id AND c.user_id = :user_id
            """),
            {"item_id": item_id, "user_id": current_user["id"]}
        ).mappings().first()

        if not row:
            raise HTTPException(status_code=404, detail="Cart item not found")

        if item.quantity > row["stock_quantity"]:
            raise HTTPException(
                status_code=400,
                detail=f"Only {row['stock_quantity']} units available"
            )

        db.execute(
            text("UPDATE cart_items SET quantity = :quantity WHERE id = :item_id"),
            {"quantity": item.quantity, "item_id": item_id}
        )
        db.commit()

        return {"message": "Cart quantity updated", "quantity": item.quantity}

    except Exception:
        db.rollback()
        raise


@router.delete("/items/{item_id}")
def remove_cart_item(
    item_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    result = db.execute(
        text("""
            DELETE ci FROM cart_items ci
            JOIN carts c ON c.id = ci.cart_id
            WHERE ci.id = :item_id AND c.user_id = :user_id
        """),
        {"item_id": item_id, "user_id": current_user["id"]}
    )
    db.commit()

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Cart item not found")

    return {"message": "Product removed from cart"}
