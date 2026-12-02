# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""HTTPS through Windows' own WinHTTP (ADB-SERTIFIKA-01). Windows decides whether a certificate can be trusted: its certificate chain engine uses the full Microsoft
trusted-root programme (a root the PC does not hold yet is fetched from Windows Update when it is first needed), follows the issuer links the server does not send, and honours
the PC's proxy settings. The program's earlier Python/OpenSSL path read only the roots that were already in the local store, so on a freshly installed Windows the chain of
dl.google.com ended at a root that was not there yet and failed with `CERTIFICATE_VERIFY_FAILED ... unable to get local issuer certificate`.

What is NEVER done here: a certificate or host-name error is never ignored (no WINHTTP_OPTION_SECURITY_FLAGS, no 'ignore' flag, nothing that turns validation off); every security setting (TLS 1.2/1.3 only, no automatic redirect, the certificate revocation check, the time limits) is checked, and when one cannot be applied the request is NOT made (what Windows lets us read back is read back: the redirect setting; the TLS protocol that was really negotiated is checked after the handshake); the revocation check is strict (a revoked certificate, or one whose revocation status cannot be determined, is refused); the whole call has a time limit; anything but
HTTPS is refused (plain http only to this computer itself, for the controlled tests); a redirect is followed only when the caller allows that address and never from https to
http; the size of an answer is capped. Nothing here connects by itself: it runs only when a caller asks, and the callers ask only after the user said yes."""
from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass
from threading import Event
from typing import BinaryIO, Callable
from urllib.parse import urlsplit, urljoin

USER_AGENT = "KASA-Mirror"
MAX_REDIRECTS = 5
LOOPBACK = ("127.0.0.1", "localhost", "[::1]", "::1")

# WinHTTP constants
_ACCESS_TYPE_AUTOMATIC_PROXY = 4
_ACCESS_TYPE_DEFAULT_PROXY = 0
_FLAG_SECURE = 0x00800000
_FLAG_ASYNC = 0x10000000
_OPTION_REDIRECT_POLICY = 88
_REDIRECT_POLICY_NEVER = 0
_OPTION_RECEIVE_TIMEOUT = 6
_OPTION_CONTEXT_VALUE = 45
_OPTION_SECURE_PROTOCOLS = 84
_OPTION_ENABLE_FEATURE = 79
_OPTION_SECURITY_INFO = 151
_ENABLE_SSL_REVOCATION = 0x00000001
_PROTOCOL_TLS1_2 = 0x00000800
_PROTOCOL_TLS1_3 = 0x00002000
_QUERY_STATUS_CODE = 19
_QUERY_FLAG_NUMBER = 0x20000000
_QUERY_RAW_HEADERS_CRLF = 22
_CALLBACK_STATUS_HANDLE_CREATED = 0x00000400
_CALLBACK_STATUS_HANDLE_CLOSING = 0x00000800
_CALLBACK_STATUS_SECURE_FAILURE = 0x00010000
_CALLBACK_STATUS_HEADERS_AVAILABLE = 0x00020000
_CALLBACK_STATUS_READ_COMPLETE = 0x00080000
_CALLBACK_STATUS_REQUEST_ERROR = 0x00200000
_CALLBACK_STATUS_SENDREQUEST_COMPLETE = 0x00400000
_CALLBACK_FLAGS = (_CALLBACK_STATUS_HANDLE_CREATED | _CALLBACK_STATUS_HANDLE_CLOSING | _CALLBACK_STATUS_SECURE_FAILURE
                   | _CALLBACK_STATUS_HEADERS_AVAILABLE | _CALLBACK_STATUS_READ_COMPLETE | _CALLBACK_STATUS_REQUEST_ERROR
                   | _CALLBACK_STATUS_SENDREQUEST_COMPLETE)
ERROR_TIMEOUT = 12002
ERROR_SECURE_FAILURE = 12175

# the reasons Windows gives for a failed certificate check (WINHTTP_CALLBACK_STATUS_FLAG_*)
_SECURE_FLAGS = ((0x1, "revocation could not be checked"), (0x2, "the certificate is not valid"), (0x4, "the certificate was revoked"),
                 (0x8, "the certificate authority is not trusted"), (0x10, "the certificate is for another host name"), (0x20, "the certificate has expired or is not yet valid"),
                 (0x40, "the certificate cannot be used for this purpose"), (0x80000000, "a security channel error"))
_ERRORS = {12007: "the server name could not be found", 12029: "no connection could be made", 12030: "the connection was lost", 12002: "the request timed out",
           12175: "the certificate could not be verified", 12038: "the certificate is for another host name", 12037: "the certificate has expired", 12044: "a client certificate is required",
           12157: "a secure channel error", 12152: "the answer was not understood"}


class HttpError(OSError):
    """The request could not be made or the answer is not usable (network, certificate, refusal of the address)."""

    def __init__(self, message: str, winerror: int = 0):
        super().__init__(message)
        self.winerror_code = winerror


class TooLargeError(HttpError):
    """The answer is larger than the caller allows."""


class HttpStatusError(HttpError):
    """The server answered with an error status (4xx, 5xx)."""

    def __init__(self, status: int):
        super().__init__(f"HTTP {status}")
        self.code = status


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict
    data: bytes


_dll = None
_status_callback = None
# After cancellation WinHTTP can still use the read buffer until HANDLE_CLOSING.
_requests = {}


class _PendingRequest:
    def __init__(self):
        self.ready = Event()
        self.callback = _status_callback
        self.buffer = ctypes.create_string_buffer(1 << 16)
        self.error = 0
        self.secure_flags = 0
        self.read_bytes = 0

    def wait(self, operation, deadline, *args):
        _remaining(deadline)
        self.ready.clear()
        started = operation(*args)
        if not started:
            code = ctypes.get_last_error()
        else:
            if not self.ready.wait(_remaining(deadline)):
                raise TimeoutError("the time allowed for the whole request has run out")
            code = self.error
        _remaining(deadline)
        if code == ERROR_TIMEOUT:
            raise TimeoutError(_describe(code, 0))
        if code or not started:
            raise HttpError(_describe(code, self.secure_flags), code)


def _on_status(_handle, context, status, info, length):
    if status == _CALLBACK_STATUS_HANDLE_CLOSING:
        _requests.pop(context, None)
        return
    pending = _requests.get(context)
    if pending is None:
        return
    if status == _CALLBACK_STATUS_SECURE_FAILURE and info and length >= 4:
        pending.secure_flags |= wintypes.DWORD.from_address(info).value
    elif status == _CALLBACK_STATUS_REQUEST_ERROR:
        # WINHTTP_ASYNC_RESULT starts with a DWORD_PTR, then the DWORD error.
        pending.error = wintypes.DWORD.from_address(info + ctypes.sizeof(ctypes.c_void_p)).value
        pending.ready.set()
    elif status in (_CALLBACK_STATUS_SENDREQUEST_COMPLETE, _CALLBACK_STATUS_HEADERS_AVAILABLE, _CALLBACK_STATUS_READ_COMPLETE):
        if status == _CALLBACK_STATUS_READ_COMPLETE:
            pending.read_bytes = length
        pending.ready.set()


def _api():
    global _dll, _status_callback
    if _dll is not None:
        return _dll
    if sys.platform != "win32":
        raise HttpError("Windows is needed for this")
    d = ctypes.WinDLL("winhttp", use_last_error=True)
    H, P, D = wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD
    d.WinHttpOpen.restype = H
    d.WinHttpOpen.argtypes = (wintypes.LPCWSTR, D, wintypes.LPCWSTR, wintypes.LPCWSTR, D)
    d.WinHttpSetTimeouts.argtypes = (H, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int)
    d.WinHttpConnect.restype = H
    d.WinHttpConnect.argtypes = (H, wintypes.LPCWSTR, wintypes.WORD, D)
    d.WinHttpOpenRequest.restype = H
    d.WinHttpOpenRequest.argtypes = (H, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, P, D)
    d.WinHttpSetOption.argtypes = (H, D, P, D)
    d.WinHttpSetOption.restype = wintypes.BOOL
    d.WinHttpQueryOption.argtypes = (H, D, P, ctypes.POINTER(D))
    d.WinHttpQueryOption.restype = wintypes.BOOL
    d.WinHttpSetTimeouts.restype = wintypes.BOOL
    d.WinHttpSendRequest.argtypes = (H, wintypes.LPCWSTR, D, P, D, D, P)
    d.WinHttpReceiveResponse.argtypes = (H, P)
    d.WinHttpQueryHeaders.argtypes = (H, D, wintypes.LPCWSTR, P, ctypes.POINTER(D), ctypes.POINTER(D))
    d.WinHttpReadData.argtypes = (H, P, D, ctypes.POINTER(D))
    d.WinHttpCloseHandle.argtypes = (H,)
    callback_type = ctypes.WINFUNCTYPE(None, H, P, D, P, D)
    d.WinHttpSetStatusCallback.restype = P
    d.WinHttpSetStatusCallback.argtypes = (H, callback_type, D, P)
    _status_callback = callback_type(_on_status)
    _dll = d
    return d


def _describe(code: int, secure_flags: int) -> str:
    if code == ERROR_SECURE_FAILURE and secure_flags:
        reasons = [text for bit, text in _SECURE_FLAGS if secure_flags & bit]
        return "the certificate was not accepted by Windows: " + "; ".join(reasons)
    return _ERRORS.get(code, f"Windows network error {code}")


def _check_address(url: str):
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme == "https" and host:
        return parts
    if parts.scheme == "http" and host in ("127.0.0.1", "localhost", "::1"):
        return parts                                        # this computer itself: only the controlled tests talk plain http, and only to a local test server
    raise HttpError("only https addresses are used")


def _apply(d, handle, option: int, value: int, what: str):
    """Sets a DWORD option and reads it back. A security setting that could not be applied (or does not read back as set) stops the request: it never goes on with weaker settings."""
    v = wintypes.DWORD(value)
    if not d.WinHttpSetOption(handle, option, ctypes.byref(v), 4):
        raise HttpError(f"the security setting '{what}' could not be applied: the request is not made", ctypes.get_last_error())
    return v


def _confirm(d, handle, option: int, expected: int, what: str, mask: int = 0xFFFFFFFF):
    got, size = wintypes.DWORD(0), wintypes.DWORD(4)
    if not d.WinHttpQueryOption(handle, option, ctypes.byref(got), ctypes.byref(size)) or (got.value & mask) != (expected & mask):
        raise HttpError(f"the security setting '{what}' is not in force: the request is not made", ctypes.get_last_error())


def _secure_protocols(d, session):
    """TLS 1.2 and 1.3 only. A Windows that does not know the 1.3 bit is asked for TLS 1.2 alone; if neither can be set the request is not made. (Windows cannot read this option back,
    so the protocol that is really negotiated is checked after the handshake: _negotiated_protocol.)"""
    for wanted in (_PROTOCOL_TLS1_2 | _PROTOCOL_TLS1_3, _PROTOCOL_TLS1_2):
        v = wintypes.DWORD(wanted)
        if d.WinHttpSetOption(session, _OPTION_SECURE_PROTOCOLS, ctypes.byref(v), 4):
            return
    raise HttpError("the security setting 'TLS 1.2/1.3 only' could not be applied: the request is not made", ctypes.get_last_error())


def _negotiated_protocol(d, request):
    """After the handshake: the protocol Windows really agreed on must be TLS 1.2 or 1.3. Anything else, or an answer that cannot be read, stops the request."""
    buffer = ctypes.create_string_buffer(708)
    size = wintypes.DWORD(708)
    if not d.WinHttpQueryOption(request, _OPTION_SECURITY_INFO, buffer, ctypes.byref(size)):
        raise HttpError("the protocol of the secure connection could not be checked: the answer is not used", ctypes.get_last_error())
    protocol = int.from_bytes(buffer.raw[:4], "little")
    if protocol not in (_PROTOCOL_TLS1_2, _PROTOCOL_TLS1_3):
        raise HttpError(f"the secure connection did not use TLS 1.2 or 1.3 (0x{protocol:x}): the answer is not used")


def _remaining(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("the time allowed for the whole request has run out")
    return remaining


def _limit_receive(d, request, phase_ms: int, deadline: float):
    # WinHTTP uses milliseconds; zero would disable the timeout.
    ms = wintypes.DWORD(max(1, min(phase_ms, int(_remaining(deadline) * 1000))))
    if not d.WinHttpSetOption(request, _OPTION_RECEIVE_TIMEOUT, ctypes.byref(ms), 4):
        raise HttpError("the receive time limit could not be applied", ctypes.get_last_error())


def _one_request(url: str, headers: dict | None, timeout: float, max_bytes: int | None, sink: BinaryIO | None, progress: Callable[[int, int], None] | None, deadline: float):
    """One request, no redirect following. Returns (status, response headers, body (empty when a sink took it)). `deadline` (time.monotonic) bounds the whole of it."""
    d = _api()
    parts = _check_address(url)
    secure = parts.scheme == "https"
    port = parts.port or (443 if secure else 80)
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    ms = max(1000, int(min(timeout, _remaining(deadline) / 4) * 1000))            # leave budget for name resolution, connection, sending and receiving
    session = connect = request = None
    try:
        session = (d.WinHttpOpen(USER_AGENT, _ACCESS_TYPE_AUTOMATIC_PROXY, None, None, _FLAG_ASYNC)
                   or d.WinHttpOpen(USER_AGENT, _ACCESS_TYPE_DEFAULT_PROXY, None, None, _FLAG_ASYNC))
        _remaining(deadline)
        if not session:
            raise HttpError(_describe(ctypes.get_last_error(), 0), ctypes.get_last_error())
        if not d.WinHttpSetTimeouts(session, ms, ms, ms, ms):
            raise HttpError("the time limits could not be applied: the request is not made", ctypes.get_last_error())
        _secure_protocols(d, session)
        connect = d.WinHttpConnect(session, parts.hostname, port, 0)
        _remaining(deadline)
        if not connect:
            raise HttpError(_describe(ctypes.get_last_error(), 0), ctypes.get_last_error())
        request = d.WinHttpOpenRequest(connect, "GET", path, None, None, None, _FLAG_SECURE if secure else 0)
        _remaining(deadline)
        if not request:
            raise HttpError(_describe(ctypes.get_last_error(), 0), ctypes.get_last_error())
        _apply(d, request, _OPTION_REDIRECT_POLICY, _REDIRECT_POLICY_NEVER, "no automatic redirect")                    # the caller decides about every redirect
        _confirm(d, request, _OPTION_REDIRECT_POLICY, _REDIRECT_POLICY_NEVER, "no automatic redirect")
        if secure:
            _apply(d, request, _OPTION_ENABLE_FEATURE, _ENABLE_SSL_REVOCATION, "certificate revocation check")        # a revoked certificate, or one whose revocation cannot be determined, is refused
        pending = _PendingRequest()
        context = ctypes.c_size_t(id(pending))
        if not d.WinHttpSetOption(request, _OPTION_CONTEXT_VALUE, ctypes.byref(context), ctypes.sizeof(context)):
            raise HttpError("the request context could not be set", ctypes.get_last_error())
        if d.WinHttpSetStatusCallback(request, pending.callback, _CALLBACK_FLAGS, None) == ctypes.c_void_p(-1).value:
            raise HttpError("the request callback could not be set", ctypes.get_last_error())
        _requests[context.value] = pending
        header_text = "".join(f"{k}: {v}\r\n" for k, v in (headers or {}).items())
        pending.wait(d.WinHttpSendRequest, deadline, request, header_text or None, -1 if header_text else 0, None, 0, 0, context.value)
        _limit_receive(d, request, ms, deadline)
        pending.wait(d.WinHttpReceiveResponse, deadline, request, None)
        if secure:
            _negotiated_protocol(d, request)
        _remaining(deadline)
        status = wintypes.DWORD(0)
        size = wintypes.DWORD(4)
        d.WinHttpQueryHeaders(request, _QUERY_STATUS_CODE | _QUERY_FLAG_NUMBER, None, ctypes.byref(status), ctypes.byref(size), None)
        needed = wintypes.DWORD(0)
        d.WinHttpQueryHeaders(request, _QUERY_RAW_HEADERS_CRLF, None, None, ctypes.byref(needed), None)
        buffer = ctypes.create_unicode_buffer(max(2, needed.value // 2 + 2))
        size = wintypes.DWORD(ctypes.sizeof(buffer))
        raw = ""
        if d.WinHttpQueryHeaders(request, _QUERY_RAW_HEADERS_CRLF, None, buffer, ctypes.byref(size), None):
            raw = buffer.value
        response_headers = {}
        for line in raw.split("\r\n")[1:]:
            if ":" in line:
                name, value = line.split(":", 1)
                response_headers[name.strip().lower()] = value.strip()
        if 300 <= status.value < 400:
            return status.value, response_headers, b""
        if status.value >= 400:
            raise HttpStatusError(status.value)
        total = int(response_headers.get("content-length", "0") or 0)
        if max_bytes is not None and total > max_bytes:
            raise TooLargeError("the answer is larger than allowed")
        body = bytearray()
        done = 0
        while True:
            _limit_receive(d, request, ms, deadline)
            pending.wait(d.WinHttpReadData, deadline, request, pending.buffer, len(pending.buffer), None)
            if pending.read_bytes == 0:
                break
            done += pending.read_bytes
            if max_bytes is not None and done > max_bytes:
                raise TooLargeError("the answer is larger than allowed")
            data = pending.buffer.raw[:pending.read_bytes]
            if sink is not None:
                sink.write(data)
            else:
                body += data
            if progress:
                progress(done, total)
        return status.value, response_headers, bytes(body)
    finally:
        for h in (request, connect, session):
            if h:
                d.WinHttpCloseHandle(h)


def fetch(url: str, *, headers: dict | None = None, timeout: float = 30, total_timeout: float | None = None, max_bytes: int | None = None, sink: BinaryIO | None = None,
          progress: Callable[[int, int], None] | None = None, accept_redirect: Callable[[str], bool] | None = None) -> Response:
    """GET `url`. `accept_redirect(address)` says whether a redirect to that address may be followed (None: no redirect is followed). A redirect from https to http is never
    followed. With `sink` the body is written there as it arrives (a download) and `Response.data` is empty. Raises HttpError (an OSError), HttpStatusError for 4xx/5xx,
    TimeoutError when the server does not answer in time. `timeout` is the limit of each phase; `total_timeout` (default: twice `timeout` plus ten seconds) is the limit of the WHOLE
    call, redirects and the reading of the body included."""
    current = url
    deadline = time.monotonic() + (total_timeout if total_timeout is not None else 2 * timeout + 10)
    for _ in range(MAX_REDIRECTS + 1):
        status, response_headers, body = _one_request(current, headers, timeout, max_bytes, sink, progress, deadline)
        _remaining(deadline)
        if 300 <= status < 400:
            location = response_headers.get("location")
            if not location:
                raise HttpError("a redirect without an address")
            target = urljoin(current, location)
            if urlsplit(current).scheme == "https" and urlsplit(target).scheme != "https":
                raise HttpError("a redirect from https to http is refused")
            _check_address(target)
            if accept_redirect is None or not accept_redirect(target):
                raise HttpError("a redirect to this address is not allowed")
            current = target
            continue
        return Response(status, response_headers, body)
    raise HttpError("too many redirects")
