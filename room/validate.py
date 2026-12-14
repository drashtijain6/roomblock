"""Checks the output files against the hard rules.

Run:  python validate.py data/registrations.csv data/hotels.json out/
"""
import csv
import json
import os
import sys
from datetime import date, timedelta

import solve


def asks_for(row, other_row):
    """Check whether one row's roommate request matches another row."""
    request = row["roommate_request"].strip().lower()
    if request == "":
        return False
    if "@" in request:
        return request == other_row["email"].strip().lower()
    return solve.same_person(request, other_row["full_name"])


def main():
    reg_file, hotel_file, out_dir = sys.argv[1], sys.argv[2], sys.argv[3]

    with open(hotel_file, encoding="utf-8-sig") as f:
        hotel_data = json.load(f)
    first_day = date.fromisoformat(hotel_data["contract_window"]["first_check_in"])
    last_day = date.fromisoformat(hotel_data["contract_window"]["last_check_out"])
    venue = [h["hotel_id"] for h in hotel_data["hotels"] if h.get("is_venue")][0]
    accessible = {}
    for hotel in hotel_data["hotels"]:
        for r in hotel["rooms"]:
            accessible[r["room_no"]] = bool(r["accessible"])

    with open(reg_file, newline="", encoding="utf-8-sig") as f:
        raw = {row["reg_id"]: row for row in csv.DictReader(f)}
    with open(os.path.join(out_dir, "rooming_list.csv"), encoding="utf-8") as f:
        housed = list(csv.DictReader(f))
    with open(os.path.join(out_dir, "exceptions.csv"), encoding="utf-8") as f:
        explained = {row["reg_id"] for row in csv.DictReader(f)}

    errors = []

    housed_ids = {h["reg_id"] for h in housed}
    for reg_id in raw:
        if reg_id not in housed_ids and reg_id not in explained:
            errors.append(reg_id + " is neither housed nor in exceptions.csv")

    nights = {}
    for h in housed:
        start = date.fromisoformat(h["check_in"])
        end = date.fromisoformat(h["check_out"])
        if start < first_day or end > last_day or end <= start:
            errors.append(h["reg_id"] + " has dates outside the contract window")
        day = start
        while day < end:
            nights.setdefault((h["room_no"], day), []).append(h["reg_id"])
            day += timedelta(days=1)

    for (room, day), people in nights.items():
        if len(people) > 2:
            errors.append(room + " has " + str(len(people)) + " guests on " + str(day))
        if len(people) == 2:
            a, b = raw[people[0]], raw[people[1]]
            a_asks = asks_for(a, b)
            b_asks = asks_for(b, a)
            if not (a_asks and b_asks):
                errors.append(people[0] + " and " + people[1] + " share a room but did not both ask")

    for h in housed:
        row = raw[h["reg_id"]]
        if solve.is_speaker(row["ticket_type"]):
            if h["hotel_id"] != venue:
                errors.append(h["reg_id"] + " is a speaker but not at the venue hotel")
            day = date.fromisoformat(h["check_in"])
            while day < date.fromisoformat(h["check_out"]):
                if len(nights[(h["room_no"], day)]) > 1:
                    errors.append(h["reg_id"] + " is a speaker sharing a room")
                day += timedelta(days=1)

        needs = False
        for other in raw.values():
            if other["email"].strip().lower() == row["email"].strip().lower():
                if solve.needs_accessible_room(other["accessibility_needs"], other["notes"]):
                    needs = True
        if needs and not accessible.get(h["room_no"], False):
            errors.append(h["reg_id"] + " needs an accessible room but did not get one")

    if errors:
        print("PROBLEMS FOUND:")
        for e in errors[:20]:
            print(" -", e)
        sys.exit(1)
    print("All checks passed: everyone accounted for, max 2 per room, sharing is mutual,")
    print("speakers alone at the venue, accessibility needs met, dates inside the window.")


main()
