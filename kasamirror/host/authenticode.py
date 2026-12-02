# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Windows' own check of a file's digital signature (Authenticode, WinVerifyTrust) and the name of the publisher who signed it (ADB-INDIRME-GUVENLIK-01). The platform-tools Google
publishes carry Google LLC's signature; the SHA-1 in Google's catalogue is only a same-origin integrity check (and SHA-1 is weak), so the signature is the strongest check the
download offers. The check includes the revocation status of the whole certificate chain; a file with no signature, a changed file, a revoked or unverifiable certificate, or another
publisher is refused."""
from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from dataclasses import dataclass

_TRUST_NAMES = {0x800B0100: "the file has no signature", 0x80096010: "the file was changed after it was signed", 0x800B010C: "the signing certificate was revoked",
                0x800B0109: "the signing certificate chain ends at a root that is not trusted", 0x800B0101: "the signing certificate has expired",
                0x80092013: "the revocation status of the signing certificate could not be determined", 0x800B0004: "the publisher is not trusted"}
_WTD_UI_NONE = 2
_WTD_REVOKE_WHOLECHAIN = 1
_WTD_CHOICE_FILE = 1
_WTD_STATEACTION_VERIFY = 1
_WTD_STATEACTION_CLOSE = 2
_WTD_REVOCATION_CHECK_CHAIN = 0x40
_WTD_REVOKE_NONE = 0
_WTD_REVOCATION_CHECK_NONE = 0x10
_CERT_NAME_SIMPLE_DISPLAY_TYPE = 4


class AuthenticodeError(OSError):
    """The file is not accepted (no signature, changed, revoked, other publisher, or the check itself could not be made)."""


class _GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]


class _FILE_INFO(ctypes.Structure):
    _fields_ = [("cbStruct", wintypes.DWORD), ("pcwszFilePath", wintypes.LPCWSTR), ("hFile", wintypes.HANDLE), ("pgKnownSubject", ctypes.c_void_p)]


class _TRUST_DATA(ctypes.Structure):
    _fields_ = [("cbStruct", wintypes.DWORD), ("pPolicyCallbackData", ctypes.c_void_p), ("pSIPClientData", ctypes.c_void_p), ("dwUIChoice", wintypes.DWORD),
                ("fdwRevocationChecks", wintypes.DWORD), ("dwUnionChoice", wintypes.DWORD), ("pFile", ctypes.POINTER(_FILE_INFO)), ("dwStateAction", wintypes.DWORD),
                ("hWVTStateData", wintypes.HANDLE), ("pwszURLReference", wintypes.LPWSTR), ("dwProvFlags", wintypes.DWORD), ("dwUIContext", wintypes.DWORD),
                ("pSignatureSettings", ctypes.c_void_p)]


class _PROVIDER_CERT(ctypes.Structure):
    _fields_ = [("cbStruct", wintypes.DWORD), ("pCert", ctypes.c_void_p)]


class _PROVIDER_SIGNER(ctypes.Structure):
    _fields_ = [("cbStruct", wintypes.DWORD), ("sftVerifyAsOf", wintypes.FILETIME), ("csCertChain", wintypes.DWORD), ("pasCertChain", ctypes.POINTER(_PROVIDER_CERT))]


@dataclass(frozen=True)
class Signature:
    status: int            # 0 = valid
    signer: str            # the publisher's simple display name ("Google LLC"), "" when there is none

    @property
    def valid(self) -> bool:
        return self.status == 0


def verify_file(path, revocation: bool = True) -> Signature:
    """Windows' verdict on the file's signature (with the revocation check of the whole chain) and the signer's name.
    revocation=False is for a file that is already on the computer (an adb found there): the signature, the chain up to a trusted root and the publisher are still
    checked, only the online revocation lookup is left out, so that an offline computer is not refused. A download always keeps the full check."""
    if sys.platform != "win32":
        raise AuthenticodeError("Windows is needed for this")
    wt = ctypes.WinDLL("wintrust", use_last_error=True)
    c32 = ctypes.WinDLL("crypt32", use_last_error=True)
    wt.WinVerifyTrust.restype = ctypes.c_long
    wt.WinVerifyTrust.argtypes = (wintypes.HWND, ctypes.POINTER(_GUID), ctypes.c_void_p)
    wt.WTHelperProvDataFromStateData.restype = ctypes.c_void_p
    wt.WTHelperProvDataFromStateData.argtypes = (wintypes.HANDLE,)
    wt.WTHelperGetProvSignerFromChain.restype = ctypes.POINTER(_PROVIDER_SIGNER)
    wt.WTHelperGetProvSignerFromChain.argtypes = (ctypes.c_void_p, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    c32.CertGetNameStringW.restype = wintypes.DWORD
    c32.CertGetNameStringW.argtypes = (ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.LPWSTR, wintypes.DWORD)
    action = _GUID(0x00AAC56B, 0xCD44, 0x11D0, (ctypes.c_ubyte * 8)(0x8C, 0xC2, 0x00, 0xC0, 0x4F, 0xC2, 0x95, 0xEE))       # WINTRUST_ACTION_GENERIC_VERIFY_V2
    info = _FILE_INFO(ctypes.sizeof(_FILE_INFO), str(path), None, None)
    data = _TRUST_DATA()
    data.cbStruct = ctypes.sizeof(_TRUST_DATA)
    data.dwUIChoice = _WTD_UI_NONE
    data.fdwRevocationChecks = _WTD_REVOKE_WHOLECHAIN if revocation else _WTD_REVOKE_NONE
    data.dwUnionChoice = _WTD_CHOICE_FILE
    data.pFile = ctypes.pointer(info)
    data.dwStateAction = _WTD_STATEACTION_VERIFY
    data.dwProvFlags = _WTD_REVOCATION_CHECK_CHAIN if revocation else _WTD_REVOCATION_CHECK_NONE
    signer = ""
    try:
        status = wt.WinVerifyTrust(None, ctypes.byref(action), ctypes.byref(data)) & 0xFFFFFFFF
        if status == 0:
            prov = wt.WTHelperProvDataFromStateData(data.hWVTStateData)
            sgnr = wt.WTHelperGetProvSignerFromChain(prov, 0, False, 0) if prov else None
            if sgnr and sgnr.contents.csCertChain and sgnr.contents.pasCertChain:
                cert = sgnr.contents.pasCertChain[0].pCert
                buf = ctypes.create_unicode_buffer(256)
                if cert and c32.CertGetNameStringW(cert, _CERT_NAME_SIMPLE_DISPLAY_TYPE, 0, None, buf, 256):
                    signer = buf.value
    finally:
        data.dwStateAction = _WTD_STATEACTION_CLOSE
        wt.WinVerifyTrust(None, ctypes.byref(action), ctypes.byref(data))
    return Signature(status, signer)


def require_signed_by(path, publisher: str, revocation: bool = True) -> Signature:
    """The file must carry a valid signature of exactly this publisher (the name Windows shows for the certificate), else AuthenticodeError."""
    sig = verify_file(path, revocation)
    if not sig.valid:
        raise AuthenticodeError(f"{getattr(path, 'name', path)}: {_TRUST_NAMES.get(sig.status, f'the signature is not valid (0x{sig.status:08X})')}")
    if sig.signer != publisher:
        raise AuthenticodeError(f"{getattr(path, 'name', path)} is signed by '{sig.signer}', not by '{publisher}'")
    return sig
