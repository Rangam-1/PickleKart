from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db
from app.services.authorization import require_admin

router = APIRouter(
    prefix="/api/admin",
    tags=["Admin"]
)


# -----------------------------
# Request schemas
# -----------------------------

class ProductCreate(BaseModel):
    category_id: int = Field(gt=0)
    name: str = Field(min_length=2, max_length=150)
    sku: str = Field(min_length=2, max_length=50)
    description: Optional[str] = None
    price: Decimal = Field(gt=0)
    weight: Optional[str] = None
    image_url: Optional[str] = None
    stock_quantity: int = Field(default=0, ge=0)


class ProductUpdate(BaseModel):
    category_id: Optional[int] = Field(default=None, gt=0)
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    sku: Optional[str] = Field(default=None, min_length=2, max_length=50)
    description: Optional[str] = None
    price: Optional[Decimal] = Field(default=None, gt=0)
    weight: Optional[str] = None
    image_url: Optional[str] = None
    is_active: Optional[bool] = None


class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: Optional[str] = None


class InventoryUpdate(BaseModel):
    stock_quantity: int = Field(ge=0)


class OrderStatusUpdate(BaseModel):
    order_status: str


# -----------------------------
# Dashboard
# -----------------------------

@router.get("/dashboard")
def admin_dashboard(
    admin: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    users = db.execute(
        text("SELECT COUNT(*) FROM users WHERE role='CUSTOMER'")
    ).scalar()

    products = db.execute(
        text("SELECT COUNT(*) FROM products WHERE is_active=1")
    ).scalar()

    orders = db.execute(
        text("SELECT COUNT(*) FROM orders")
    ).scalar()

    revenue = db.execute(
        text("""
            SELECT COALESCE(SUM(total_amount), 0)
            FROM orders
            WHERE payment_status='PAID'
        """)
    ).scalar()

    return {
        "customers": users,
        "active_products": products,
        "total_orders": orders,
        "total_revenue": float(revenue)
    }


# -----------------------------
# Product management
# -----------------------------

@router.get("/products")
def admin_get_products(
    admin: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    rows = db.execute(
        text("""
            SELECT p.*, c.name AS category,
                   COALESCE(i.stock_quantity, 0) AS stock_quantity
            FROM products p
            LEFT JOIN categories c ON c.id=p.category_id
            LEFT JOIN inventory i ON i.product_id=p.id
            ORDER BY p.id DESC
        """)
    ).mappings().all()

    return {"total": len(rows), "products": [dict(row) for row in rows]}


@router.post("/products", status_code=201)
def create_product(
    product: ProductCreate,
    admin: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    try:
        category = db.execute(
            text("SELECT id FROM categories WHERE id=:id"),
            {"id": product.category_id}
        ).first()

        if not category:
            raise HTTPException(status_code=404, detail="Category not found")

        result = db.execute(
            text("""
                INSERT INTO products
                (category_id, name, sku, description, price,
                 weight, image_url, is_active)
                VALUES
                (:category_id, :name, :sku, :description, :price,
                 :weight, :image_url, 1)
            """),
            {
                "category_id": product.category_id,
                "name": product.name,
                "sku": product.sku,
                "description": product.description,
                "price": product.price,
                "weight": product.weight,
                "image_url": product.image_url
            }
        )

        product_id = result.lastrowid

        db.execute(
            text("""
                INSERT INTO inventory (product_id, stock_quantity)
                VALUES (:product_id, :stock_quantity)
            """),
            {
                "product_id": product_id,
                "stock_quantity": product.stock_quantity
            }
        )

        db.commit()

        return {
            "message": "Product created successfully",
            "product_id": product_id
        }

    except Exception:
        db.rollback()
        raise


@router.put("/products/{product_id}")
def update_product(
    product_id: int,
    product: ProductUpdate,
    admin: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    allowed_fields = {
        "category_id", "name", "sku", "description",
        "price", "weight", "image_url", "is_active"
    }

    updates = product.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided")

    if "category_id" in updates:
        category = db.execute(
            text("SELECT id FROM categories WHERE id=:id"),
            {"id": updates["category_id"]}
        ).first()

        if not category:
            raise HTTPException(status_code=404, detail="Category not found")

    updates = {
        key: value for key, value in updates.items()
        if key in allowed_fields
    }

    updates["is_active"] = (
        int(updates["is_active"])
        if "is_active" in updates else None
    )

    values = {key: value for key, value in updates.items() if value is not None}
    # Explicit None values are supported for nullable fields.
    values = {
        key: value for key, value in updates.items()
        if key in allowed_fields
    }

    assignments = ", ".join(f"{key}=:{key}" for key in values)

    values["product_id"] = product_id

    result = db.execute(
        text(f"UPDATE products SET {assignments} WHERE id=:product_id"),
        values
    )
    db.commit()

    if result.rowcount == 0:
        exists = db.execute(
            text("SELECT id FROM products WHERE id=:id"),
            {"id": product_id}
        ).first()
        if not exists:
            raise HTTPException(status_code=404, detail="Product not found")

    return {"message": "Product updated successfully"}


@router.delete("/products/{product_id}")
def deactivate_product(
    product_id: int,
    admin: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    result = db.execute(
        text("""
            UPDATE products SET is_active=0
            WHERE id=:product_id
        """),
        {"product_id": product_id}
    )
    db.commit()

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Product not found")

    return {"message": "Product deactivated successfully"}


# -----------------------------
# Category management
# -----------------------------

@router.get("/categories")
def admin_get_categories(
    admin: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    rows = db.execute(
        text("""
            SELECT c.id, c.name, c.description, COUNT(p.id) AS product_count
            FROM categories c
            LEFT JOIN products p ON p.category_id=c.id
            GROUP BY c.id, c.name, c.description
            ORDER BY c.id
        """)
    ).mappings().all()

    return {"categories": [dict(row) for row in rows]}


@router.post("/categories", status_code=201)
def create_category(
    category: CategoryCreate,
    admin: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    result = db.execute(
        text("""
            INSERT INTO categories (name, description)
            VALUES (:name, :description)
        """),
        {
            "name": category.name,
            "description": category.description
        }
    )
    db.commit()

    return {
        "message": "Category created successfully",
        "category_id": result.lastrowid
    }


# -----------------------------
# Inventory management
# -----------------------------

@router.get("/inventory")
def get_inventory(
    admin: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    rows = db.execute(
        text("""
            SELECT p.id AS product_id, p.name, p.sku,
                   i.stock_quantity, i.updated_at
            FROM products p
            JOIN inventory i ON i.product_id=p.id
            ORDER BY p.id
        """)
    ).mappings().all()

    return {"inventory": [dict(row) for row in rows]}


@router.put("/inventory/{product_id}")
def update_inventory(
    product_id: int,
    inventory: InventoryUpdate,
    admin: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    result = db.execute(
        text("""
            UPDATE inventory
            SET stock_quantity=:quantity
            WHERE product_id=:product_id
        """),
        {
            "quantity": inventory.stock_quantity,
            "product_id": product_id
        }
    )
    db.commit()

    if result.rowcount == 0:
        raise HTTPException(
            status_code=404,
            detail="Product inventory not found"
        )

    return {
        "message": "Inventory updated successfully",
        "product_id": product_id,
        "stock_quantity": inventory.stock_quantity
    }


# -----------------------------
# Order management
# -----------------------------

@router.get("/orders")
def admin_get_orders(
    admin: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    rows = db.execute(
        text("""
            SELECT o.id, o.user_id, u.name AS customer_name,
                   o.address_id, o.total_amount,
                   o.order_status, o.payment_status, o.created_at
            FROM orders o
            JOIN users u ON u.id=o.user_id
            ORDER BY o.created_at DESC
        """)
    ).mappings().all()

    return {"total": len(rows), "orders": [dict(row) for row in rows]}


@router.put("/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    request: OrderStatusUpdate,
    admin: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    valid_statuses = {
        "CONFIRMED", "SHIPPED", "DELIVERED", "CANCELLED"
    }

    new_status = request.order_status.upper()

    if new_status not in valid_statuses:
        raise HTTPException(
            status_code=400,
            detail="Invalid order status"
        )

    try:
        order = db.execute(
            text("""
                SELECT id, order_status, payment_status
                FROM orders
                WHERE id=:order_id
                FOR UPDATE
            """),
            {"order_id": order_id}
        ).mappings().first()

        if not order:
            raise HTTPException(status_code=404, detail="Order not found")

        if order["order_status"] == "CANCELLED":
            raise HTTPException(
                status_code=400,
                detail="Cancelled order cannot be changed"
            )

        if order["order_status"] == "DELIVERED":
            raise HTTPException(
                status_code=400,
                detail="Delivered order cannot be changed"
            )

        if new_status == "CANCELLED":
            items = db.execute(
                text("""
                    SELECT product_id, quantity
                    FROM order_items
                    WHERE order_id=:order_id
                """),
                {"order_id": order_id}
            ).mappings().all()

            for item in items:
                db.execute(
                    text("""
                        UPDATE inventory
                        SET stock_quantity=stock_quantity + :quantity
                        WHERE product_id=:product_id
                    """),
                    {
                        "quantity": item["quantity"],
                        "product_id": item["product_id"]
                    }
                )

            payment_status = (
                "REFUNDED" if order["payment_status"] == "PAID"
                else order["payment_status"]
            )

            db.execute(
                text("""
                    UPDATE orders
                    SET order_status=:status,
                        payment_status=:payment_status
                    WHERE id=:order_id
                """),
                {
                    "status": new_status,
                    "payment_status": payment_status,
                    "order_id": order_id
                }
            )
        else:
            db.execute(
                text("""
                    UPDATE orders
                    SET order_status=:status
                    WHERE id=:order_id
                """),
                {"status": new_status, "order_id": order_id}
            )

        db.commit()

        return {
            "message": "Order status updated successfully",
            "order_id": order_id,
            "order_status": new_status
        }

    except Exception:
        db.rollback()
        raise
