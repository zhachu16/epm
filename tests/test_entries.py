"""Per-period values typed as in a spreadsheet: "=20+30.1" as well as 50.1."""

import pytest
from pydantic import ValidationError

from epm import Workspace, load_model
from epm.model import Metric
from epm.model.entries import EntryError, entry_value


@pytest.mark.parametrize(
    "text, value",
    [
        ("=20+30.1", 50.1),
        ("=0.05+0.04", 0.09),  # 15 significant digits, not 0.09000000000000001
        ("= 2 * (3 + 4) ", 14),
        ("=10-4/2", 8),
        ("=10-2-3", 5),
        ("=100/4/5", 5),
        ("=-2*-3", 6),
        ("=+.5", 0.5),
        ("=1e3", 1000),
        ("=007+1", 8),  # a spreadsheet reads 007 as 7
        ("=1.005*2", 2.01),
    ],
)
def test_entries_give_numbers(text, value):
    assert entry_value(text) == value


@pytest.mark.parametrize(
    "text",
    ["=", "= ", "=20+", "20+30", "=2**3", "=2^3", "=(1+2", "=1+2)", "=1/0", "=1/(2-2)"]
    + ["=0x10", "=1_000", "=2j", "=a+1", "=sum(1,2)", "=1,2", "=1e", "=True"],
)
def test_bad_entries_are_refused(text):
    with pytest.raises(EntryError):
        entry_value(text)


def test_the_model_keeps_entries_as_typed():
    m = Metric(value={"2025": " =20+30.1 ", "2026": "0.5", "2027": 3, "2028": None})
    assert m.value == {"2025": "=20+30.1", "2026": 0.5, "2027": 3.0, "2028": None}
    with pytest.raises(ValidationError, match="value for 2025: '=1/0' divides by zero"):
        Metric(value={"2025": "=1/0"})
    with pytest.raises(ValidationError, match="'abc' is not a number"):
        Metric(value={"2025": "abc"})
    with pytest.raises(ValidationError):
        Metric(value="=1+2")  # a single value is a number


def test_the_engine_uses_their_values():
    model = load_model(
        {
            "axes": {"fy": {"values": [2025, 2026]}},
            "settings": {"default_axis": "fy"},
            "metrics": {
                "a": {"value": {"2025": "=20+30.1", "2026": 4}},
                "b": {"formula": "a * 2"},
            },
        }
    )
    values = Workspace(model).run().values
    assert values["a"].tolist() == [50.1, 4]
    assert values["b"].tolist() == [100.2, 8]
