"""Outward-rounded decimal intervals for positive geometric calculations.

The arithmetic context is owned by each interval. Decisions use interval bounds;
overlapping intervals yield None rather than an assumed engineering tolerance.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from decimal import Context, Decimal, ROUND_CEILING, ROUND_FLOOR
from fractions import Fraction
from functools import lru_cache
from math import isqrt

class Interval:

    def __init__(self, lower, upper=None, *, precision=60):
        self.lower = Decimal(lower)
        self.upper = self.lower if upper is None else Decimal(upper)
        self.precision = precision
        if not self.lower.is_finite() or not self.upper.is_finite() or self.lower > self.upper:
            raise ValueError('Invalid finite interval')

    @classmethod
    def rational(cls, value, *, precision):
        value = Fraction(value)
        a, b = (Decimal(value.numerator), Decimal(value.denominator))
        return cls(Context(prec=precision, rounding=ROUND_FLOOR).divide(a, b), Context(prec=precision, rounding=ROUND_CEILING).divide(a, b), precision=precision)

    def _other(self, value):
        if isinstance(value, Interval):
            if value.precision != self.precision:
                raise ValueError('Mixed interval precision')
            return value
        return Interval.rational(value, precision=self.precision)

    def _binary(self, value, operation):
        other = self._other(value)
        low = Context(prec=self.precision, rounding=ROUND_FLOOR)
        high = Context(prec=self.precision, rounding=ROUND_CEILING)
        if operation == 'divide' and other.lower <= 0 <= other.upper:
            raise ValueError('Interval divisor includes zero')
        pairs = [(a, b) for a in (self.lower, self.upper) for b in (other.lower, other.upper)]
        lower = min((getattr(low, operation)(a, b) for a, b in pairs))
        upper = max((getattr(high, operation)(a, b) for a, b in pairs))
        return Interval(lower, upper, precision=self.precision)

    def __add__(self, other):
        return self._binary(other, 'add')

    def __sub__(self, other):
        return self._binary(other, 'subtract')

    def __mul__(self, other):
        return self._binary(other, 'multiply')

    def __truediv__(self, other):
        return self._binary(other, 'divide')

    def __radd__(self, other):
        return self._other(other) + self

    def __rsub__(self, other):
        return self._other(other) - self

    def __rmul__(self, other):
        return self._other(other) * self

    def __rtruediv__(self, other):
        return self._other(other) / self

    def sqrt(self):
        if self.lower < 0:
            raise ValueError('Negative square-root interval')
        if self.lower == self.upper:
            q = Fraction(self.lower)
            a, b = (isqrt(q.numerator), isqrt(q.denominator))
            if a * a == q.numerator and b * b == q.denominator:
                return Interval.rational(Fraction(a, b), precision=self.precision)
        context = Context(prec=self.precision)
        lower = context.next_minus(context.sqrt(self.lower)) if self.lower else Decimal(_piping_reference_rc3('rc3:b3112.interval:62:86'))
        upper = context.next_plus(context.sqrt(self.upper))
        return Interval(lower, upper, precision=self.precision)

    def le(self, other):
        other = self._other(other)
        return True if self.upper <= other.lower else False if self.lower > other.upper else None

    def display(self):
        """Round the exact midpoint once; retain bounds for all decisions."""
        from .exact import decimal_display
        return decimal_display((Fraction(self.lower) + Fraction(self.upper)) / 2)

@lru_cache(maxsize=16)
def pi_interval(precision):

    def atan_inverse(n):
        total = Fraction(_piping_reference_rc3('rc3:b3112.interval:79:23'))
        power = Fraction(_piping_reference_rc3('rc3:b3112.interval:79:41'), n)
        k = 0
        while True:
            total += power / (2 * k + 1) if k % 2 == 0 else -power / (2 * k + 1)
            power /= n * n
            k += 1
            next_term = power / (2 * k + 1)
            if next_term < Fraction(_piping_reference_rc3('rc3:b3112.interval:84:34'), _piping_reference_rc3('rc3:b3112.interval:84:36') ** (precision + _piping_reference_rc3('rc3:b3112.interval:84:51'))):
                other = total + (next_term if k % 2 == 0 else -next_term)
                return (min(total, other), max(total, other))
    a, b = atan_inverse(5)
    c, d = atan_inverse(239)
    lower, upper = (_piping_reference_rc3('rc3:b3112.interval:88:16') * a - _piping_reference_rc3('rc3:b3112.interval:88:21') * d, _piping_reference_rc3('rc3:b3112.interval:88:25') * b - _piping_reference_rc3('rc3:b3112.interval:88:30') * c)
    return Interval(Interval.rational(lower, precision=precision).lower, Interval.rational(upper, precision=precision).upper, precision=precision)

def tan_half_degrees(offset, *, precision=60):
    """Bound tan(offset*pi/360) for 0 < offset < 180, without float conversion."""
    degrees = Fraction(offset) / 2
    if not 0 < degrees < 90:
        raise ValueError('Half-angle must be strictly between 0 and 90 degrees')
    if degrees == 45:
        return Interval(1, precision=precision)
    complement = degrees > 45
    small = 90 - degrees if complement else degrees
    x = pi_interval(precision) * Interval.rational(small / 180, precision=precision)
    square = x * x

    def series(cosine):
        term = Interval(1, precision=precision) if cosine else x
        total = term
        k = 0
        while True:
            k += 1
            term = term * square / ((2 * k - 1) * (2 * k) if cosine else 2 * k * (2 * k + 1))
            total = total - term if k % 2 else total + term
            if term.upper < Decimal(f"1e-{precision + _piping_reference_rc3('rc3:b3112.interval:109:50')}"):
                return total + Interval(term.upper.copy_negate(), term.upper, precision=precision)
    sine, cosine = (series(False), series(True))
    return cosine / sine if complement else sine / cosine

def sin_degrees(angle, *, precision=60):
    """Enclose sin(angle*pi/180), for an exact angle in [0,90] degrees."""
    if isinstance(angle, (str, float, bool)):
        raise ValueError('Angle must be an exact number')
    angle = Fraction(angle)
    if not 0 <= angle <= 90:
        raise ValueError('Sine angle must be between 0 and 90 degrees')
    if angle in _piping_reference('b3112.interval:119:16'):
        return Interval(int(angle == 90), precision=precision)
    if angle in _piping_reference('b3112.interval:120:16'):
        return Interval.rational({_piping_reference_rc3('rc3:b3112.interval:123:34'): Fraction(_piping_reference_rc3('rc3:b3112.interval:123:46'), _piping_reference_rc3('rc3:b3112.interval:123:48')), _piping_reference_rc3('rc3:b3112.interval:123:51'): Fraction(_piping_reference_rc3('rc3:b3112.interval:123:63'), _piping_reference_rc3('rc3:b3112.interval:123:65')), _piping_reference_rc3('rc3:b3112.interval:123:68'): Fraction(_piping_reference_rc3('rc3:b3112.interval:123:80'), _piping_reference_rc3('rc3:b3112.interval:123:82'))}[angle], precision=precision).sqrt()
    tangent = tan_half_degrees(angle, precision=precision)
    return 2 * tangent / (1 + tangent * tangent)
