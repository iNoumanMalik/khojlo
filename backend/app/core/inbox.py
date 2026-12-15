"""Which mailbox an email address reaches (Module 8 R2, SRS BR-28).

"Ali.Raza+2@gmail.com" and "aliraza@gmail.com" arrive in the same one, so they'd be one
person opening many accounts. Sign-up allows one account for each mailbox.
"""
from __future__ import annotations

_GMAIL = ("gmail.com", "googlemail.com")


def inbox_key(email: str) -> str:
    """The same for every address that reaches one mailbox. Never send email to it."""
    local, _, domain = email.strip().lower().rpartition("@")
    local = local.split("+", 1)[0] or local
    if domain in _GMAIL:  # Gmail ignores dots
        local, domain = local.replace(".", ""), _GMAIL[0]
    return f"{local}@{domain}"
