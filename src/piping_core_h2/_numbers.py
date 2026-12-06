"""Exact numeric helpers shared by the standalone APIs."""

from decimal import Decimal
from enum import Enum
from fractions import Fraction


def decimal_exact(value):
    """Represent a terminating rational exactly, independent of Decimal context."""
    value=Fraction(value);denominator=value.denominator
    twos=fives=0
    while denominator%2==0:twos+=1;denominator//=2
    while denominator%5==0:fives+=1;denominator//=5
    if denominator!=1:raise ValueError("Rational has no finite Decimal representation")
    places=max(twos,fives)
    numerator=value.numerator*2**(places-twos)*5**(places-fives)
    return Decimal(f'{numerator}e-{places}')


def _dimension(value, label, *, allow_zero=False):
    if isinstance(value, (str, bool, float, Enum)):
        raise ValueError(f"{label} requires an exact numeric value")
    try:
        exact = Fraction(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"{label} must be finite") from error
    if exact < 0 or (exact == 0 and not allow_zero):
        raise ValueError(f"{label} is outside its valid range")
    return exact


def _exact(value):
    if isinstance(value, (str, float, bool, Enum)):
        raise ValueError("Provide an exact numeric value")
    try:
        return Fraction(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError("Provide a finite numeric value") from error
