from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db

router = APIRouter(prefix="/api/categories", tags=["Categories"])

@router.get("/")
def get_categories(db: Session = Depends(get_db)):
    query = text("""
        SELECT
            c.id,
            c.name,
            c.description,
            COUNT(p.id) AS product_count
        FROM categories c
        LEFT JOIN products p
            ON p.category_id = c.id AND p.is_active = 1
        GROUP BY c.id, c.name, c.description
        ORDER BY c.id
    """)

    rows = db.execute(query).mappings().all()
    return {"total": len(rows), "categories": [dict(row) for row in rows]}
