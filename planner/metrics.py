"""Calendar-aware calculations. Missing observations are not zeros."""

import pandas as pd


def streak(values):
    count = 0
    previous = None
    for day, value in values.sort_index().iloc[::-1].items():
        if (
            pd.isna(value)
            or value <= 0
            or (previous is not None and (previous - day).days != 1)
        ):
            break
        count += 1
        previous = day
    return count


def fortnight(values):
    if values.empty or (values.index.max() - values.index.min()).days < 27:
        return None
    start = values.index.max() - pd.Timedelta(days=13)
    recent = values.loc[start:].mean()
    prior = values.loc[
        start - pd.Timedelta(days=14) : start - pd.Timedelta(days=1)
    ].mean()
    return None if pd.isna(prior + recent) else recent - prior


def projection(weights):
    valid = weights.dropna()
    if len(valid) < 3:
        return None
    # Center elapsed calendar days to fit a line without importing a model library.
    x = (valid.index - valid.index[-1]).days.to_numpy(dtype=float)
    centered = x - x.mean()
    rate = (centered @ valid.to_numpy()) / (centered @ centered)
    return rate, valid.mean() - rate * x.mean()


def clipboard_row(headers, inputs):
    """Return one TSV row in sheet order. Never interpret notes as formulas."""
    cells = []
    for name in headers:
        value = inputs.get(name)
        text = "" if value is None else str(value)
        text = text.replace("\t", " ").replace("\r", " ").replace("\n", " ").strip()
        if text.startswith(("=", "+", "-", "@")):
            text = "'" + text
        cells.append(text)
    return "\t".join(cells)
