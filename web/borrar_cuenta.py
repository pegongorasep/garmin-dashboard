"""Public account-deletion instructions (Google Play requires a URL reachable without the app or a session)."""
from fastapi import APIRouter, Request

from .deps import render

router = APIRouter()


@router.get("/borrar-cuenta")
def borrar_cuenta_publica(request: Request):
    return render(request, "borrar_cuenta.html")
