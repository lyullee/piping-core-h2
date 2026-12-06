"""Exact rational comparisons and separate, explicitly rounded display conversions."""
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from dataclasses import dataclass


def decimal_display(value, *, precision=34):
    value=Fraction(value)
    with localcontext(Context(prec=precision)):
        return Decimal(value.numerator)/Decimal(value.denominator)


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


@dataclass(frozen=True)
class RadicalBalance:
    """Exact test rational_available + multiplier*sqrt(radicand) >= required.

    Retain the signed multiplier: squaring an inequality without its sign gates
    would incorrectly accept a negative contribution. Display rounding is unused.
    """
    required: Fraction
    rational_available: Fraction
    multiplier: Fraction
    radicand: Fraction

    def __post_init__(self):
        for name in ('required','rational_available','multiplier','radicand'):
            raw=getattr(self,name)
            if isinstance(raw,(str,float,bool)):raise ValueError('Radical balance requires exact numeric inputs')
            try:value=Fraction(raw)
            except (TypeError,ValueError,OverflowError,ZeroDivisionError) as error:
                raise ValueError('Radical balance requires finite exact numeric inputs') from error
            object.__setattr__(self,name,value)
        if self.radicand<0:raise ValueError('Radicand must be nonnegative')

    @property
    def met(self):
        residual=self.required-self.rational_available
        squared=self.multiplier**2*self.radicand
        if self.multiplier>=0:return residual<=0 or squared>=residual**2
        return residual<=0 and squared<=residual**2
