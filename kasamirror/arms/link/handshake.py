# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Proves to the phone that we know the session token, and checks that the phone knows it too."""
from __future__ import annotations

import hashlib
import hmac
import socket

from ...ports import tr
from .wire import MAGIC, read_exact



def proof(token: bytes, side: bytes, nonce: bytes, name: str) -> bytes:
    return hmac.new(token, side + nonce + name.encode("utf-8"), hashlib.sha256).digest()


def authenticate(sock: socket.socket, token: bytes, name: str):
    """Answer the server's challenge and check its proof in return (both sides must know the token)."""
    if read_exact(sock, 4) != MAGIC:
        raise RuntimeError(tr("err.server_version"))
    nonce = read_exact(sock, 16)
    sock.sendall(proof(token, b"C", nonce, name))
    if read_exact(sock, 1) != b"\x01":
        raise RuntimeError(tr("err.auth_refused"))
    if not hmac.compare_digest(read_exact(sock, 32), proof(token, b"S", nonce, name)):
        raise RuntimeError(tr("err.auth_proof"))
