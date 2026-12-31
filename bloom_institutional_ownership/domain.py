from pydantic import Field, model_validator

from .runtime import BaseRecord, Percent


class Record(BaseRecord):
    period: str = Field(pattern=r"^[0-9]{4}-Q[1-4]$")
    fpi: Percent
    dii: Percent
    promoters: Percent
    other: Percent

    @model_validator(mode="after")
    def total(self):
        if abs(self.fpi + self.dii + self.promoters + self.other - 100) > 0.011:
            raise ValueError(
                "Ownership categories must total 100% within rounding tolerance"
            )
        return self


def analyze(rows):
    series = {}
    for r in rows:
        series.setdefault(r.entity, {}).setdefault(r.period, r)
    out = {}
    for entity, history in series.items():
        periods = sorted(history, reverse=True)
        cur = history[periods[0]]
        prev = history[periods[1]] if len(periods) > 1 else None
        out[entity] = dict(
            period=cur.period,
            institutions=round(cur.fpi + cur.dii, 3),
            fpi_change=round(cur.fpi - prev.fpi, 3) if prev else None,
            dii_change=round(cur.dii - prev.dii, 3) if prev else None,
        )
    return out
