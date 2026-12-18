# backend/app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import auth, budgets, categories, payment_plans, transactions

app = FastAPI(title="Ledgewise API")
app.include_router(transactions.router)
app.include_router(payment_plans.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(categories.router)
app.include_router(budgets.router)

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
