"""Small tests for the helper functions.  Run:  python test_solve.py"""
from datetime import date
import solve


def test_dates():
    assert solve.read_date("2027-02-04") == date(2027, 2, 4)
    assert solve.read_date("04/02/2027") == date(2027, 2, 4)
    assert solve.read_date("04-02-2027") == date(2027, 2, 4)
    assert solve.read_date("4th Feb") == date(2027, 2, 4)
    assert solve.read_date("Feb 4") == date(2027, 2, 4)
    assert solve.read_date("7 February") == date(2027, 2, 7)
    assert solve.read_date("") is None
    assert solve.read_date("blah") is None


def test_yes_no():
    for text in ["Yes", "yes please", "Y", "TRUE"]:
        assert solve.yes_or_no(text) is True
    for text in ["No", "not needed", "No - local", "No, I live in Panjim", "FALSE"]:
        assert solve.yes_or_no(text) is False


def test_accessibility():
    assert solve.needs_accessible_room("Wheelchair user")
    assert solve.needs_accessible_room("Crutches (fractured ankle), cannot do stairs")
    assert not solve.needs_accessible_room("Jain food")
    assert not solve.needs_accessible_room("nil")


def test_names():
    assert solve.same_person("vikram s", "Vikram Singh")
    assert solve.same_person("rohan", "Rohan Iyer")
    assert not solve.same_person("vikram s", "Kiran Iyer")


for name in list(globals()):
    if name.startswith("test_"):
        globals()[name]()
        print("ok", name)
