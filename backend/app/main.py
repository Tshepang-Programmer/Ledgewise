# backend/app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import auth, categories, transactions

app = FastAPI(title="Ledgewise API")
app.include_router(transactions.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(categories.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
