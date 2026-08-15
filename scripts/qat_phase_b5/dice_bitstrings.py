"""Decode occupation strings emitted by ``parse_dice_dets_bin``.

That parser writes masks with ``format(mask, '020b')``.  The CSV is standard
big-endian binary text, so ``int(bits, 2)`` recovers the repository mask whose
orbital 0 is the least-significant bit.  This is distinct from provider
bitstrings, which are reversed by the measured-bit decoder.
"""
from __future__ import annotations


def bits_to_int(bits: str) -> int:
    value = str(bits)
    if not value or set(value) - {"0", "1"}:
        raise ValueError(f"Dice occupation string must be binary: {bits!r}")
    return int(value, 2)
