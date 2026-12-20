"""Importi in centesimi interi e calcolo delle rate."""
from decimal import Decimal, ROUND_HALF_UP


def to_cent(importo: str) -> int:
    """'350.00' -> 35000. Rifiuta importi con piu' di 2 decimali."""
    cent = Decimal(importo) * 100
    if cent != cent.to_integral_value():
        raise ValueError(f"Importo con piu' di 2 decimali: {importo}")
    return int(cent)


def format_eur(cent: int) -> str:
    """35000 -> '350,00 €' (formato italiano)."""
    euro, resto = divmod(abs(cent), 100)
    segno = "-" if cent < 0 else ""
    return f"{segno}{euro},{resto:02d} €"


def calcola_rate(quota_cent: int, percentuali: list[int]) -> list[int]:
    """Divide la quota in rate secondo le percentuali.

    Tutte le rate tranne l'ultima: percentuale arrotondata al centesimo.
    Ultima rata: quota meno le precedenti, cosi' la somma e' sempre esatta.
    """
    if sum(percentuali) != 100:
        raise ValueError(f"Le percentuali devono sommare 100, non {sum(percentuali)}")
    rate = []
    for p in percentuali[:-1]:
        importo = (Decimal(quota_cent) * p / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        rate.append(int(importo))
    rate.append(quota_cent - sum(rate))
    return rate
