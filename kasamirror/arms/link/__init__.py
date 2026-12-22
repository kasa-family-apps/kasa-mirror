# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Link arm: everything between the PC and one phone's server (start, authenticate, receive, decode,
send input). Its control centre is LinkArm; the other files are its suckers, each with one job:

  server_launcher  push and start the server with a fresh secret, connect
  handshake        mutual proof of the secret
  wire             the byte format of both directions
  pipeline         packets -> decoded -> scaled picture (two threads)
  ffdecode         H.264 decoding and scaling with the LGPL FFmpeg that ships with PySide6
  control_channel  touch, keys, text and scroll sent to the phone
  phone_link       one phone's connection, wiring the parts above
  light_session    a connection to a phone's server without a picture (control only), for keeping a phone that is not mirrored awake
"""
from __future__ import annotations

from ...ports import Device
from .light_session import LightSession
from .phone_link import PhoneLink


class LinkArm:
    """Opens connections to phones. It does not know what shows or uses the picture."""

    def open(self, device: Device, **options) -> PhoneLink:
        """A link for `device`. Call start() on it once everything that listens to it is connected."""
        return PhoneLink(device.serial, **options)

    @staticmethod
    def light_session(serial: str) -> LightSession:
        """A connection to this phone's server without a picture (call open() on it, close() when done)."""
        return LightSession(serial)


__all__ = ["LinkArm", "PhoneLink"]
