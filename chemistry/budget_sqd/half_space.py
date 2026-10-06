"""One-spin-sector representation used by half-space SQD methods.

Orbital p is bit p (least-significant bit is orbital zero), matching
``Determinant`` throughout chemistry/budget_sqd.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
import hashlib
from typing import Iterable

from .determinants import Determinant


@dataclass(frozen=True, order=True)
class SpinString:
    bits: int

    def validate(self, norb: int, nelec: int) -> None:
        if norb <= 0 or nelec < 0 or nelec > norb:
            raise ValueError("invalid orbital/electron count")
        if self.bits < 0 or self.bits.bit_length() > norb:
            raise ValueError("spin string has bits outside active space")
        if self.bits.bit_count() != nelec:
            raise ValueError("spin string has the wrong electron count")

    def to_bitstring(self, norb: int) -> str:
        if norb <= 0 or self.bits < 0 or self.bits.bit_length() > norb:
            raise ValueError("spin string does not fit active space")
        return "".join("1" if (self.bits >> p) & 1 else "0" for p in range(norb))

    @property
    def sha256(self) -> str:
        return hashlib.sha256(f"half-space-spin/v1:{self.bits}".encode("ascii")).hexdigest()


def split_joint_determinant(det: Determinant, norb: int, nelec: tuple[int, int] | None = None) -> tuple[SpinString, SpinString]:
    if det.alpha < 0 or det.beta < 0 or det.alpha.bit_length() > norb or det.beta.bit_length() > norb:
        raise ValueError("joint determinant does not fit active space")
    if nelec is not None:
        det.validate(norb, nelec)
    return SpinString(det.alpha), SpinString(det.beta)


def combine_spin_strings(alpha: SpinString | int, beta: SpinString | int, norb: int,
                         nelec: tuple[int, int] | None = None) -> Determinant:
    a = alpha if isinstance(alpha, SpinString) else SpinString(int(alpha))
    b = beta if isinstance(beta, SpinString) else SpinString(int(beta))
    if a.bits.bit_length() > norb or b.bits.bit_length() > norb:
        raise ValueError("spin string has bits outside active space")
    det = Determinant(a.bits, b.bits)
    if nelec is not None:
        det.validate(norb, nelec)
    return det


def is_valid_spin_string(bits: int | SpinString, norb: int, nelec: int) -> bool:
    try:
        (bits if isinstance(bits, SpinString) else SpinString(int(bits))).validate(norb, nelec)
        return True
    except (ValueError, TypeError):
        return False


def enumerate_spin_strings(norb: int, nelec: int) -> tuple[SpinString, ...]:
    if norb < 0 or nelec < 0 or nelec > norb:
        raise ValueError("invalid orbital/electron count")
    return tuple(SpinString(sum(1 << p for p in occ)) for occ in combinations(range(norb), nelec))
