# backend/app/main.py

from fastapi import FastAPI

app = FastAPI(title="Ledgewise API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
