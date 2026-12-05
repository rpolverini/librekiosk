"""QR as a boolean matrix; the overlay draws it, so no imaging library is needed."""
from __future__ import annotations
import qrcode


def qr_matrix(text: str) -> list[list[bool]]:
    q = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
    q.add_data(text)
    q.make(fit=True)
    return q.get_matrix()
