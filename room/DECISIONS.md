# Decisions I made

1. **Dates are day first.** `04/02/2027` means 4 February. No year typed means 2027. If a date can't be read, I don't guess - the row goes to `exceptions.csv`.
2. **Same email = same person.** I use the latest form they sent, because the notes say things like "Updated travel dates" and "Resubmitting with correct dates". Older forms are listed as SUPERSEDED. A person who cancelled and then re-registered ("I can come after all") is housed.
3. **Cancelled** (any spelling) = not housed. Three people are marked Confirmed but their note says to cancel. I treated them as cancelled and flagged them for ops to confirm.
4. **Check-out before check-in** (3 people): I assumed the boxes were swapped, fixed it and flagged it. One of them, Varun Nair, supports this: Arjun Patel and he asked for each other.
5. **Dates outside 3-7 Feb** are cut to the window (5 people, e.g. "Coming a day early"). We only cover nights inside the window.
6. **Accessibility** is found by words like wheelchair, mobility, step-free, crutches, stairs. Diet notes (Jain food, nut allergy) and "nil" don't count. If any of a person's forms mentions it, it counts. All 8 are in accessible rooms.
7. **Roommates**: I match by email, full name, or first name + initial ("Vikram S"). It only works if both asked for each other. If their nights never overlap, they are housed separately. Speakers never share, so those requests are ignored (and logged).
8. **"I'll mostly stay at my parents' place"** but room = Yes: I still house them and flag it, because a missing room is worse than an extra one.
9. **People who don't want a room** (24) are not housed but are listed in `exceptions.csv` so every registration is accounted for.
10. **Overflow**: when a night is over capacity, the shortest stays are moved first. Here that is five one-night stays on 4 Feb (209 stays, 204 rooms). I checked that 5 is the least possible for this data. This simple rule is not guaranteed best for every possible input.
11. **Colleagues**: when choosing between free rooms I prefer a hotel where a colleague already is. It's only a preference, so it never causes extra overflow.
