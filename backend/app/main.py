from fastapi import FastAPI
from app.routers.admin import router as admin_router
from app.routers.addresses import router as addresses_router
from app.routers.orders import router as orders_router
from app.routers.cart import router as cart_router
from fastapi.middleware.cors import CORSMiddleware

from app.routers.products import router as products_router
from app.routers.categories import router as categories_router
from app.routers.auth import router as auth_router
from app.routers.users import router as users_router

app = FastAPI(
    title="PickleKart API",
    description="Online Pickles E-Commerce Application",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(products_router)
app.include_router(categories_router)
app.include_router(auth_router)
app.include_router(users_router)

@app.get("/")
def home():
    return {"message": "Welcome to PickleKart", "status": "Running"}

@app.get("/health")
def health():
    return {"status": "healthy", "application": "PickleKart Backend"}

app.include_router(cart_router)

app.include_router(orders_router)

app.include_router(addresses_router)

app.include_router(admin_router)
