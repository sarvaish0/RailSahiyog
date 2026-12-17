from datetime import date
from typing import Any

import pytest

from railsahiyog_api.timetable.build import day_number
from railsahiyog_api.timetable.categories import FREIGHT, SUBURBAN, classify
from railsahiyog_api.timetable.gtfs import Calendar, calendar_from_service_id


def test_freight_and_suburban_trains_are_dropped(mini_build: dict[str, Any]) -> None:
    numbers = {t[0] for t in mini_build["trains"]}
    assert numbers == {"12001", "12003", "12005", "12007"}
    assert mini_build["stats"]["dropped"] == {"freight": 1, "suburban": 1}


def test_running_days_from_service_id(mini_build: dict[str, Any]) -> None:
    tuesday_only = next(t for t in mini_build["trains"] if t[0] == "12007")
    assert tuesday_only[3:6] == [day_number(date(2027, 1, 1)), day_number(date(2027, 12, 31)), 2]
    assert mini_build["stats"]["calendar_from_service_id"] == 1


def test_stop_times_past_midnight_are_kept(mini_build: dict[str, Any]) -> None:
    train = next(t for t in mini_build["trains"] if t[0] == "12007")
    assert [s[1:] for s in train[6]] == [[1380, 1380], [1530, 1530]]


def test_same_city_transfers_default_to_90_minutes(mini_build: dict[str, Any]) -> None:
    assert sorted(mini_build["transfers"]) == [["C1", "C2", 90, False], ["C2", "C1", 90, False]]


@pytest.mark.parametrize(
    ("number", "name", "category"),
    [
        ("00111", "BIRD-SGTY RAPID CARGO", FREIGHT),
        ("00441", "CP-PTNR VP SPL", FREIGHT),
        ("01149", "BIRD-SGTY JPP-RCS", FREIGHT),
        ("00908", "SGTY -KKF PARCEL TRAIN", FREIGHT),
        ("37272", "BDC-HWH LOCAL", SUBURBAN),
        ("31231", "SDAH-BPLOCAL", SUBURBAN),
        ("64052", "GZB-PWL EMU", SUBURBAN),
        ("96101", "S", SUBURBAN),
        ("47164", "UR-LPI", SUBURBAN),
        ("12951", "MUMBAI RAJDHANI", "rajdhani"),
        ("12002", "NDLS RKMP SHATABDI", "shatabdi"),
        ("12051", "JAN SHATABDI EXP", "jan_shatabdi"),
        ("06531", "BNC-CBP MEX EMU", "memu"),
        ("08117", "PKU-DGHA EMU SPECIAL", "emu"),
        ("14731", "KISAN EXPRESS", "mail_express"),
        ("55606", "SKHV-GHY PASSENGER", "passenger"),
        ("22439", "VANDE BHARAT EXP", "vande_bharat"),
        ("94801", "NAMO BHARAT RAPID RAIL", "other"),
    ],
)
def test_classify(number: str, name: str, category: str) -> None:
    assert classify(number, name) == category


def test_calendar_from_service_id() -> None:
    assert calendar_from_service_id("Mon-Wed-Sun_20260329-20270830") == Calendar(
        date(2026, 3, 29), date(2027, 8, 30), 0b1000101
    )
    assert calendar_from_service_id("Fri_20991231-20270830") is None
    assert calendar_from_service_id("weird") is None
