from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.database import get_db

router = APIRouter(
    prefix="/api/products",
    tags=["Products"]
)


@router.get("/")
def get_products(db: Session = Depends(get_db)):
    query = text("""
        SELECT
            p.id,
            p.name,
            p.sku,
            p.description,
            p.price,
            p.weight,
            p.image_url,
            c.name AS category,
            i.stock_quantity
        FROM products p
        LEFT JOIN categories c ON p.category_id = c.id
        LEFT JOIN inventory i ON p.id = i.product_id
        WHERE p.is_active = TRUE
        ORDER BY p.id
    """)

    result = db.execute(query).mappings().all()

    return {
        "total": len(result),
        "products": [dict(row) for row in result]
    }


@router.get("/{product_id}")
def get_product(product_id: int, db: Session = Depends(get_db)):
    query = text("""
        SELECT p.*, c.name AS category, i.stock_quantity
        FROM products p
        LEFT JOIN categories c ON p.category_id = c.id
        LEFT JOIN inventory i ON p.id = i.product_id
        WHERE p.id = :product_id AND p.is_active = TRUE
    """)

    product = db.execute(
        query, {"product_id": product_id}
    ).mappings().first()

    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    return dict(product)
