"""Pasarela de pago SIMULADA.

No mueve dinero ni se conecta con ningún banco. Solo acepta los números de
prueba que publican las pasarelas; cualquier otra tarjeta se rechaza y nunca
se guarda ni se registra. Para cobrar de verdad habría que sustituir `charge`
y `refund` por una pasarela real (por ejemplo, su página de pago alojada).
"""
import re
import secrets

from . import clock
from .errors import ApiError

TEST_CARDS = {
    "4242424242424242": ("Visa", None),
    "5555555555554444": ("Mastercard", None),
    "4000000000000002": ("Visa", "El banco rechazó la tarjeta. Prueba con otra."),
    "4000000000009995": ("Visa", "La tarjeta no tiene fondos suficientes."),
}


def charge(card, amount_cents):
    """Valida la tarjeta de prueba y devuelve los datos seguros del pago."""
    if amount_cents <= 0:
        raise ValueError("El importe debe ser positivo")
    card = card if isinstance(card, dict) else {}
    number = re.sub(r"[\s-]", "", str(card.get("number", "")))
    if number not in TEST_CARDS:
        raise ApiError(
            "Este cobro es una simulación: usa solo la tarjeta de prueba 4242 4242 4242 4242.",
            402,
            "number",
        )
    match = re.fullmatch(r"(0[1-9]|1[0-2])\s*/\s*(\d{2})", str(card.get("expiry", "")).strip())
    today = clock.today()
    if not match or (2000 + int(match[2]), int(match[1])) < (today.year, today.month):
        raise ApiError("Revisa la fecha de vencimiento (MM/AA).", 402, "expiry")
    if not re.fullmatch(r"\d{3}", str(card.get("cvc", "")).strip()):
        raise ApiError("El código de seguridad tiene 3 números.", 402, "cvc")
    brand, declined = TEST_CARDS[number]
    if declined:
        raise ApiError(declined, 402, "number")
    return {"ref": "sim_" + secrets.token_hex(8), "brand": brand, "last4": number[-4:]}


def refund(payment_ref):
    if not payment_ref.startswith("sim_"):
        raise ValueError("Pago desconocido")
