# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Encode a short text as a QR Code symbol (model 2).

Limits: byte mode with UTF-8 text, error correction level M, versions 1 to 6,
at most 106 bytes. The quiet zone is not included in the result.
Written from the rules of ISO/IEC 18004 without a library.
"""

import re
from itertools import groupby

# Level M, versions 1..6: (data codewords, EC codewords per block, blocks).
# Within each of these versions all blocks have the same size.
_VERSIONS = (
    (16, 10, 1),
    (28, 16, 1),
    (44, 26, 1),
    (64, 18, 2),
    (86, 24, 2),
    (108, 16, 4),
)

# The eight data mask conditions; a module at (row i, column j) is inverted when true.
_MASKS = (
    lambda i, j: (i + j) % 2 == 0,
    lambda i, j: i % 2 == 0,
    lambda i, j: j % 3 == 0,
    lambda i, j: (i + j) % 3 == 0,
    lambda i, j: (i // 2 + j // 3) % 2 == 0,
    lambda i, j: i * j % 2 + i * j % 3 == 0,
    lambda i, j: (i * j % 2 + i * j % 3) % 2 == 0,
    lambda i, j: ((i + j) % 2 + i * j % 3) % 2 == 0,
)

# Powers and logarithms of alpha = 2 in GF(256), modulo x^8 + x^4 + x^3 + x^2 + 1.
_EXP = [1]
for _ in range(254):
    _EXP.append((_EXP[-1] << 1) ^ (0x11D if _EXP[-1] & 0x80 else 0))
_LOG = {value: power for power, value in enumerate(_EXP)}


def _multiply(a: int, b: int) -> int:
    """Product of two elements of GF(256)."""
    return _EXP[(_LOG[a] + _LOG[b]) % 255] if a and b else 0


def _error_correction(block: bytes, count: int) -> bytes:
    """Reed-Solomon check codewords: remainder of block(x) * x^count / generator(x)."""
    # Generator = product of (x - alpha^k) for k < count, highest degree first.
    generator = [1]
    for k in range(count):
        generator = [
            high ^ _multiply(low, _EXP[k])
            for high, low in zip(generator + [0], [0] + generator)
        ]
    work = bytearray(block) + bytearray(count)
    for position in range(len(block)):
        factor = work[position]
        for offset, coefficient in enumerate(generator):
            work[position + offset] ^= _multiply(coefficient, factor)
    return bytes(work[-count:])


def _codewords(payload: bytes) -> tuple[int, bytes]:
    """Pick the smallest version and return it with its final codeword sequence."""
    length = len(payload)
    # Mode indicator and character count take 12 bits, so a block of data
    # codewords holds two payload bytes fewer than its own size.
    for version, (size, checks, count) in enumerate(_VERSIONS, start=1):
        if length <= size - 2:
            break
    else:
        maximum = _VERSIONS[-1][0] - 2
        raise ValueError(f"text is {length} bytes in UTF-8; the maximum is {maximum}")
    # Mode 0100, 8-bit count, payload, 4-bit terminator 0000. This always ends on
    # a byte boundary and always fits, so no further bit padding is ever needed.
    header = (0b0100 << 8) | length
    bits = ((header << 8 * length) | int.from_bytes(payload)) << 4
    data = bits.to_bytes(length + 2)
    data += (bytes((0xEC, 0x11)) * size)[: size - len(data)]
    step = size // count
    blocks = [data[start : start + step] for start in range(0, size, step)]
    check_blocks = [_error_correction(block, checks) for block in blocks]
    # Interleave column by column: all data codewords first, then all check codewords.
    columns = [*zip(*blocks), *zip(*check_blocks)]
    return version, bytes(value for column in columns for value in column)


def _format_modules(side: int, mask: int) -> dict[tuple[int, int], bool]:
    """Both copies of the format information, keyed by (row, column)."""
    data = mask  # The two level bits for M are 00, above the three mask bits.
    remainder = data << 10
    for shift in range(4, -1, -1):  # BCH(15,5), generator 10100110111
        if remainder >> (10 + shift) & 1:
            remainder ^= 0b10100110111 << shift
    word = ((data << 10) | remainder) ^ 0b101010000010010
    # Positions listed from bit 0 (least significant) to bit 14.
    first = [(r, 8) for r in (0, 1, 2, 3, 4, 5, 7, 8)]
    first += [(8, c) for c in (7, 5, 4, 3, 2, 1, 0)]
    second = [(8, side - 1 - k) for k in range(8)]
    second += [(side - 7 + k, 8) for k in range(7)]
    return {
        cell: bool(word >> bit & 1)
        for copy in (first, second)
        for bit, cell in enumerate(copy)
    }


def _function_modules(side: int) -> dict[tuple[int, int], bool]:
    """All modules that carry no data; format cells are only reserved here."""
    cells = {}
    for k in range(side):  # timing patterns
        cells[6, k] = cells[k, 6] = k % 2 == 0
    # Concentric squares: (center row, center column, radius, light rings).
    # A finder has radius 4 here so that its separator is drawn with it.
    squares = [(r, c, 4, (2, 4)) for r, c in ((3, 3), (3, side - 4), (side - 4, 3))]
    if side > 21:  # versions 2..6 have a single alignment pattern
        squares.append((side - 7, side - 7, 2, (1,)))
    for row, column, radius, light in squares:
        for dr in range(-radius, radius + 1):
            for dc in range(-radius, radius + 1):
                r, c = row + dr, column + dc
                if 0 <= r < side and 0 <= c < side:
                    cells[r, c] = max(abs(dr), abs(dc)) not in light
    cells.update(_format_modules(side, 0))
    cells[side - 8, 8] = True  # the fixed dark module
    return cells


def _data_path(side: int, reserved: dict) -> list[tuple[int, int]]:
    """Free modules in placement order: two-column strips, right to left, zigzag."""
    # Right-hand column of each strip; the vertical timing column 6 is skipped.
    strips = [*range(side - 1, 6, -2), 5, 3, 1]
    path = []
    for index, right in enumerate(strips):
        rows = range(side) if index % 2 else range(side - 1, -1, -1)
        path += [
            (r, c) for r in rows for c in (right, right - 1) if (r, c) not in reserved
        ]
    return path


def _penalty(matrix: list[list[bool]]) -> int:
    """Total penalty score of a finished symbol (rules N1 to N4)."""
    side = len(matrix)
    score = 0
    for line in [*matrix, *zip(*matrix)]:
        # N1: runs of five or more equal modules score their length minus 2.
        runs = (sum(1 for _ in run) for _, run in groupby(line))
        score += sum(length - 2 for length in runs if length >= 5)
        # N3: 1011101 with four light modules on at least one side.
        text = "0000" + "".join("1" if dark else "0" for dark in line) + "0000"
        for match in re.finditer("(?=1011101)", text):
            at = match.start()
            if "0000" in (text[at - 4 : at], text[at + 7 : at + 11]):
                score += 40
    # N2: every 2x2 block of one colour.
    for upper, lower in zip(matrix, matrix[1:]):
        for c in range(side - 1):
            if upper[c] == upper[c + 1] == lower[c] == lower[c + 1]:
                score += 3
    # N4: full 5 % steps of |dark share - 50 %|, computed in integers.
    total = side * side
    dark = sum(map(sum, matrix))
    return score + 10 * (abs(20 * dark - 10 * total) // total)


def encode(text: str, mask: int | None = None) -> list[list[bool]]:
    """Return the symbol for text as rows of modules (True = dark), no quiet zone.

    mask selects data mask 0..7; None picks the one with the lowest penalty.
    Raises ValueError for an unknown mask or a text longer than 106 UTF-8 bytes.
    """
    if mask is not None and mask not in range(8):
        raise ValueError(f"mask must be None or 0..7, not {mask!r}")
    version, codewords = _codewords(text.encode("utf-8"))
    side = 17 + 4 * version
    fixed = _function_modules(side)
    path = _data_path(side, fixed)
    bits = [bool(value >> shift & 1) for value in codewords for shift in range(7, -1, -1)]
    bits += [False] * (len(path) - len(bits))  # remainder bits
    placed = dict(zip(path, bits, strict=True))

    def build(number: int) -> list[list[bool]]:
        cells = fixed | _format_modules(side, number)
        condition = _MASKS[number]
        cells.update({(r, c): bit != condition(r, c) for (r, c), bit in placed.items()})
        return [[cells[r, c] for c in range(side)] for r in range(side)]

    if mask is not None:
        return build(mask)
    # min() keeps the first of equal scores, i.e. the lower mask number.
    return min(map(build, range(8)), key=_penalty)
