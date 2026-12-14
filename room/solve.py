"""RoomBlock - makes a rooming list from the registration export.

Run:  python solve.py data/registrations.csv data/hotels.json out/

The idea, in order:
  1. read and clean every row (dates, yes/no, cancelled, duplicates ...)
  2. pair up people who asked for each other
  3. if some night has more stays than rooms, send the shortest stays to the overflow hotel
  4. put every other stay into a real room
  5. write rooming_list.csv, exceptions.csv and print a summary
"""
import csv
import json
import os
import re
import sys
from datetime import date, timedelta

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
FREE_MAIL = ["gmail.com", "outlook.com", "yahoo.com", "hotmail.com", "icloud.com"]



def read_date(text):
    """Turn supported date formats into a date, or return None."""
    text = text.strip().lower().replace(",", " ")
    if text == "":
        return None

    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if m:
        year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", text)
        if m:
            day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        else:
            m = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]+)(?:\s+(\d{4}))?", text)
            if m:
                day, month_name, year = int(m.group(1)), m.group(2), m.group(3)
            else:
                m = re.fullmatch(r"([a-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?(?:\s+(\d{4}))?", text)
                if not m:
                    return None
                month_name, day, year = m.group(1), int(m.group(2)), m.group(3)
            if month_name[:3] not in MONTHS:
                return None
            month = MONTHS.index(month_name[:3]) + 1
            year = int(year) if year else 2027

    try:
        return date(year, month, day)
    except ValueError:
        return None


def yes_or_no(text):
    text = text.strip().lower()
    if text.startswith("y") or text.startswith("t"):
        return True
    if text.startswith("n") or text.startswith("f"):
        return False
    return None


def is_speaker(ticket_type):
    return "speaker" in ticket_type.lower()


def needs_accessible_room(*texts):
    """Check mobility-related text without counting food or nil responses."""
    words = ["wheelchair", "mobility", "step-free", "step free", "stairs", "crutch",
             "accessible", "ramp", "roll-in", "walker"]
    for text in texts:
        for word in words:
            if word in text.lower():
                return True
    return False


def company_of(company_text, email):
    text = company_text.lower()
    for word in ["independent", "self", "student", "university", "college"]:
        if word in text:
            return None
    domain = email.split("@")[-1]
    if domain not in FREE_MAIL:
        return domain.split(".")[0]
    inside_brackets = re.search(r"\(([^)]+)\)", text)
    if inside_brackets:
        text = inside_brackets.group(1)
    words = re.findall(r"[a-z0-9]+", text)
    return words[0] if words else None


def same_person(request, name):
    a = request.replace(".", "").split()
    b = name.lower().replace(".", "").split()
    if not a or not b or a[0] != b[0]:
        return False
    if len(a) == 1:
        return True
    if len(b) == 1:
        return False
    last_a, last_b = a[-1], b[-1]
    if len(last_a) == 1 or len(last_b) == 1:
        return last_a[0] == last_b[0]
    return last_a == last_b


def who_is_meant(guest, everyone):
    request = guest["roommate"].strip().lower()
    if request == "":
        return []
    found = []
    for other in everyone:
        if other is guest:
            continue
        if "@" in request:
            if other["email"] == request:
                found.append(other)
        else:
            for name in other["names"]:
                if same_person(request, name):
                    found.append(other)
                    break
    return found


def clean_guests(rows, first_day, last_day, problems):
    by_email = {}
    for row in rows:
        by_email.setdefault(row["email"].strip().lower(), []).append(row)

    guests = []
    for email in sorted(by_email):
        group = sorted(by_email[email], key=lambda r: (r["submitted_at"], r["reg_id"]))
        row = group[-1]
        reg = row["reg_id"]
        for old in group[:-1]:
            problems.append((old["reg_id"], "SUPERSEDED",
                             "Same email submitted again later (" + reg + "), using that one."))

        status = row["status"].lower()
        note = row["notes"].strip()
        if "cancel" in status:
            problems.append((reg, "CANCELLED", "Status says cancelled."))
            continue
        if "cancel" in note.lower():
            problems.append((reg, "CANCELLED_BY_NOTE",
                             "Status is Confirmed but the note says: '" + note + "'. Please confirm."))
            continue
        wants = yes_or_no(row["accommodation_needed"])
        if wants is None:
            problems.append((reg, "NEEDS_HUMAN", "Can't tell if a room is wanted."))
            continue
        if wants is False:
            problems.append((reg, "NO_ROOM_WANTED", "Doesn't want accommodation."))
            continue

        check_in = read_date(row["check_in"])
        check_out = read_date(row["check_out"])
        if check_in is None or check_out is None:
            problems.append((reg, "NEEDS_HUMAN", "Wants a room but the dates are missing/unreadable."))
            continue
        if check_out < check_in:
            problems.append((reg, "DATES_SWAPPED",
                             "Check-out was before check-in, so I swapped them. Please confirm."))
            check_in, check_out = check_out, check_in
        if check_in == check_out:
            problems.append((reg, "NEEDS_HUMAN", "Check-in and check-out are the same day."))
            continue

        start = max(check_in, first_day)
        end = min(check_out, last_day)
        if end <= start:
            problems.append((reg, "NEEDS_HUMAN", "No nights fall inside the contract window."))
            continue
        if (start, end) != (check_in, check_out):
            problems.append((reg, "DATES_CLIPPED", "Asked for " + str(check_in) + " to " +
                             str(check_out) + ", we only cover " + str(start) + " to " + str(end) + "."))
        if "parents" in note.lower():
            problems.append((reg, "PLEASE_CONFIRM", "Wants a room but note says: '" + note + "'."))

        names = []
        access = False
        for r in group:
            names.append(r["full_name"].strip())
            if needs_accessible_room(r["accessibility_needs"], r["notes"]):
                access = True
        guests.append({
            "reg_id": reg, "email": email, "names": names,
            "name": max(names, key=len),
            "speaker": is_speaker(row["ticket_type"]),
            "access": access,
            "start": (start - first_day).days,
            "end": (end - first_day).days,
            "roommate": row["roommate_request"],
            "company": company_of(row["company"], email),
        })
    return guests


def make_bookings(guests, problems):
    pair_of = {}
    for g in guests:
        if g["reg_id"] in pair_of or g["roommate"].strip() == "":
            continue
        mutual = [o for o in who_is_meant(g, guests) if g in who_is_meant(o, guests)]
        if len(mutual) == 1 and len(
                [x for x in who_is_meant(mutual[0], guests) if mutual[0] in who_is_meant(x, guests)]) == 1:
            other = mutual[0]
            if g["speaker"] or other["speaker"]:
                problems.append((g["reg_id"], "ROOMMATE_NOT_DONE",
                                 "Speakers get a room alone, so not sharing with " + other["name"] + "."))
            elif max(g["start"], other["start"]) >= min(g["end"], other["end"]):
                problems.append((g["reg_id"], "ROOMMATE_NOT_DONE",
                                 "Both asked for each other but their nights never overlap."))
            else:
                pair_of[g["reg_id"]] = other
                pair_of[other["reg_id"]] = g
        else:
            problems.append((g["reg_id"], "ROOMMATE_NOT_DONE",
                             "Asked for '" + g["roommate"] + "' but it isn't mutual / clear."))

    bookings = []
    done = set()
    for g in guests:
        if g["reg_id"] in done:
            continue
        members = [g]
        if g["reg_id"] in pair_of:
            members.append(pair_of[g["reg_id"]])
        for m in members:
            done.add(m["reg_id"])
        bookings.append({
            "guests": members,
            "start": min(m["start"] for m in members),
            "end": max(m["end"] for m in members),
            "speaker": any(m["speaker"] for m in members),
            "access": any(m["access"] for m in members),
            "company": members[0]["company"],
            "room": None,
        })
    return bookings


def pick_overflow(bookings, number_of_rooms, number_of_nights):
    """Move the shortest eligible stays to overflow when capacity is exceeded."""
    overflow = []
    for night in range(number_of_nights):
        while True:
            here = [b for b in bookings if b["start"] <= night < b["end"] and b not in overflow]
            if len(here) <= number_of_rooms:
                break
            movable = [b for b in here if not b["speaker"] and not b["access"]]
            movable.sort(key=lambda b: (b["end"] - b["start"], b["guests"][0]["reg_id"]))
            overflow.append(movable[0])
    return overflow


def room_is_free(room, start, end):
    for s, e in room["busy"]:
        if start < e and s < end:
            return False
    return True


def wasted_nights(room, start, end):
    before = 0
    after = 99
    for s, e in room["busy"]:
        if e <= start and e > before:
            before = e
        if s >= end and s < after:
            after = s
    return (start - before) + (after - end)


def put_in_room(booking, room):
    room["busy"].append((booking["start"], booking["end"]))
    booking["room"] = room


def assign_rooms(bookings, overflow, rooms, venue):
    inside = [b for b in bookings if b not in overflow]
    failed = []
    hotels_used = {}

    def best_room(booking, allowed_rooms):
        options = [r for r in allowed_rooms if room_is_free(r, booking["start"], booking["end"])]
        if not options:
            return None
        company = booking["company"]

        def score(r):
            colleagues_here = 0 if r["hotel"] in hotels_used.get(company, []) else 1
            return (colleagues_here,
                    r["accessible"],
                    r["hotel"] == venue,
                    wasted_nights(r, booking["start"], booking["end"]),
                    r["room_no"])
        return min(options, key=score)

    def place(booking, allowed_rooms):
        room = best_room(booking, allowed_rooms)
        if room is None:
            failed.append(booking)
            return
        put_in_room(booking, room)
        hotels_used.setdefault(booking["company"], []).append(room["hotel"])

    venue_rooms = [r for r in rooms if r["hotel"] == venue]
    accessible_rooms = [r for r in rooms if r["accessible"]]

    order = sorted(inside, key=lambda b: (b["start"], -b["end"], b["guests"][0]["reg_id"]))
    for b in order:
        if b["speaker"]:
            allowed = venue_rooms
            if b["access"]:
                allowed = [r for r in venue_rooms if r["accessible"]]
            place(b, allowed)
    for b in order:
        if b["access"] and not b["speaker"]:
            place(b, accessible_rooms)
    for b in order:
        if not b["access"] and not b["speaker"]:
            place(b, rooms)
    return failed


def main():
    if len(sys.argv) != 4:
        print("usage: python solve.py registrations.csv hotels.json out/")
        return

    reg_file, hotel_file, out_dir = sys.argv[1], sys.argv[2], sys.argv[3]

    with open(hotel_file, encoding="utf-8-sig") as f:
        hotel_data = json.load(f)
    first_day = date.fromisoformat(hotel_data["contract_window"]["first_check_in"])
    last_day = date.fromisoformat(hotel_data["contract_window"]["last_check_out"])
    rate = hotel_data["overflow"]["rate_inr_per_room_night"]
    number_of_nights = (last_day - first_day).days

    rooms = []
    venue = ""
    for hotel in hotel_data["hotels"]:
        if hotel.get("is_venue"):
            venue = hotel["hotel_id"]
        for r in hotel["rooms"]:
            rooms.append({"hotel": hotel["hotel_id"], "room_no": r["room_no"],
                          "accessible": bool(r["accessible"]), "busy": []})

    with open(reg_file, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    problems = []
    guests = clean_guests(rows, first_day, last_day, problems)
    bookings = make_bookings(guests, problems)
    overflow = pick_overflow(bookings, len(rooms), number_of_nights)
    failed = assign_rooms(bookings, overflow, rooms, venue)
    for b in failed:
        if b["speaker"] or b["access"]:
            for g in b["guests"]:
                problems.append((g["reg_id"], "NEEDS_HUMAN", "No suitable room found."))
        else:
            overflow.append(b)

    result = []
    label = 0
    for b in bookings:
        if b in overflow:
            label += 1
            hotel_id, room_no = "OVERFLOW", "OVF-" + str(label).zfill(3)
        elif b["room"] is not None:
            hotel_id, room_no = b["room"]["hotel"], b["room"]["room_no"]
        else:
            continue
        for g in b["guests"]:
            result.append([g["reg_id"], g["name"], hotel_id, room_no,
                           (first_day + timedelta(days=g["start"])).isoformat(),
                           (first_day + timedelta(days=g["end"])).isoformat()])
    result.sort()

    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "rooming_list.csv"), "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["reg_id", "name", "hotel_id", "room_no", "check_in", "check_out"])
        writer.writerows(result)
    problems.sort()
    with open(os.path.join(out_dir, "exceptions.csv"), "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["reg_id", "action", "reason"])
        writer.writerows(problems)

    hotel_ids = [h["hotel_id"] for h in hotel_data["hotels"]]
    lines = ["night".ljust(12) + "".join(h.rjust(8) for h in hotel_ids) + "OVERFLOW".rjust(10)]
    overflow_nights = 0
    for night in range(number_of_nights):
        line = (first_day + timedelta(days=night)).isoformat().ljust(12)
        for h in hotel_ids:
            used = 0
            for r in rooms:
                if r["hotel"] == h and any(s <= night < e for s, e in r["busy"]):
                    used += 1
            line += str(used).rjust(8)
        in_overflow = sum(1 for b in overflow if b["start"] <= night < b["end"])
        overflow_nights += in_overflow
        lines.append(line + str(in_overflow).rjust(10))
    lines.append("Overflow room-nights: " + str(overflow_nights) +
                 "   cost: Rs " + format(overflow_nights * rate, ","))
    lines.append("Guests housed: " + str(len(result)) + "   exceptions rows: " + str(len(problems)))
    summary = "\n".join(lines)
    print(summary)
    with open(os.path.join(out_dir, "summary.txt"), "w", encoding="utf-8") as f:
        f.write(summary + "\n")


if __name__ == "__main__":
    main()
