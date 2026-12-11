from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app import config
from app.routers import auth, health, lists, products, refs

app = FastAPI(title="Flyon Yiwu Market API", version="0.1.0", docs_url="/api/docs", openapi_url="/api/openapi.json")

if config.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
app.add_middleware(GZipMiddleware, minimum_size=1000)

for r in (health.router, auth.router, lists.router, products.router, refs.router):
    app.include_router(r, prefix="/api")
