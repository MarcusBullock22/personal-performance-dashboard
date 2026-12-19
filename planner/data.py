"""Normalize the existing daily log without changing the source sheet."""

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from io import BytesIO

import pandas as pd
import requests

WEIGHT = "Weight (lbs)"
WORK = "Workout Minutes"
STUDY = "Study Hours"
PLAY = "Gaming Hours"
SCORE = "Eating Score (1-5)"
CAL = "Calories"
NOTE = "Milestone / Career Note"
NUMBERS = (WEIGHT, WORK, SCORE, CAL, STUDY, PLAY)


@dataclass
class Log:
    days: pd.DataFrame
    headers: tuple[str, ...]
    skipped: int
    duplicates: int


def normalize(frame):
    frame = frame.copy()
    frame.columns = frame.columns.str.strip()
    headers = tuple(frame.columns)
    if "Date" not in headers or not set(headers).intersection((*NUMBERS, NOTE)):
        raise ValueError("Expected Date and at least one tracking column.")
    frame["Date"] = pd.to_datetime(
        frame.Date, format="mixed", errors="coerce"
    ).dt.normalize()
    skipped = int(frame.Date.isna().sum())
    frame = frame.dropna(subset=["Date"]).set_index("Date")
    for name in NUMBERS:
        if name not in frame:
            frame[name] = float("nan")
            continue
        raw = frame[name].astype(str).str.replace(",", "", regex=False)
        values = pd.to_numeric(raw, errors="coerce").replace(
            [float("inf"), -float("inf")], float("nan")
        )
        frame[name] = values.where(values >= 0)
    frame[WEIGHT] = frame[WEIGHT].where(frame[WEIGHT] > 0)
    frame[SCORE] = frame[SCORE].where(frame[SCORE].between(1, 5))
    frame[NOTE] = (
        frame.get(NOTE, pd.Series(index=frame.index, dtype=str))
        .fillna("")
        .astype(str)
        .str.strip()
    )
    duplicates = int(frame.index.duplicated().sum())
    if duplicates:
        # Later edits replace earlier readings, but retain all journal entries.
        notes = frame.groupby(level=0)[NOTE].agg(
            lambda rows: " · ".join(filter(bool, rows))
        )
        frame = frame.groupby(level=0).last()
        frame[NOTE] = notes
    return Log(frame.sort_index(), headers, skipped, duplicates)


class LogSource(ABC):
    """Adapters supply raw rows. All sources share the same validation rules."""

    @abstractmethod
    def read(self) -> pd.DataFrame: ...

    def load(self) -> Log:
        return normalize(self.read())


@dataclass(frozen=True)
class GoogleSheet(LogSource):
    sheet_id: str
    gid: str

    def __post_init__(self):
        if (
            not re.fullmatch(r"[A-Za-z0-9_-]+", self.sheet_id)
            or not self.gid.isdecimal()
        ):
            raise ValueError("Check the spreadsheet ID and numeric tab ID.")

    @property
    def base(self):
        return f"https://docs.google.com/spreadsheets/d/{self.sheet_id}"

    @property
    def editor(self):
        return f"{self.base}/edit#gid={self.gid}"

    def read(self):
        response = requests.get(
            f"{self.base}/export",
            params={"format": "csv", "gid": self.gid},
            timeout=(4, 12),
        )
        response.raise_for_status()
        if "html" in response.headers.get("Content-Type", "").lower():
            raise ValueError("Google returned a sign-in page.")
        return pd.read_csv(
            BytesIO(response.content),
            encoding="utf-8-sig",
            keep_default_na=False,
            dtype=str,
        )


class Example(LogSource):
    """Deterministic sample for local development and tests."""

    def read(self):
        from math import sin

        return pd.DataFrame(
            [
                {
                    "Date": date,
                    WEIGHT: 212 - i * 0.08 + sin(i),
                    CAL: 1990 + i * 127 % 370,
                    WORK: [25, 0, 30, 45, 20, 0, 50][i % 7],
                    SCORE: 3 + i % 3,
                    STUDY: [1, 1.5, 0, 2, 0.5, 1, 2][i % 7],
                    PLAY: i % 3,
                    NOTE: {
                        9: "Finished the first practice exam",
                        29: "Completed a 5K walk",
                        39: "Published a portfolio project",
                    }.get(i, ""),
                }
                for i, date in enumerate(
                    pd.date_range(end=pd.Timestamp.today().normalize(), periods=42)
                )
            ]
        )
