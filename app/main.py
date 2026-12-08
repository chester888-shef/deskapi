from fastapi import FastAPI

from app.auth import AnyRole
from app.routers import orders, promo_codes, reports, reservations

app = FastAPI(title="DeskAPI")
for module in (orders, reports, reservations, promo_codes):
    app.include_router(module.router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/me")
def me(user: AnyRole):
    return {"id": user.id, "email": user.email, "role": user.role}
