# RoomBlock - rooming list for Konkan Tech Summit 2027

Reads the messy registration export and works out who sleeps in which room on which
nights. Anything that needs a person to look at it goes into `exceptions.csv`.

Only plain Python 3 is needed (no packages to install).

## How to run

```
python solve.py data/registrations.csv data/hotels.json out/
```

Output (same input always gives the same output):

- `out/rooming_list.csv` - one row per housed guest
- `out/exceptions.csv` - every registration that was not housed or that I corrected
- `out/summary.txt` - the summary below

Check the result and run the tests:

```
python validate.py data/registrations.csv data/hotels.json out/
python test_solve.py
```

## Summary of the result

```
night             CB      PG      SS  OVERFLOW
2027-02-03        22      15       0         0
2027-02-04        80      70      54         5
2027-02-05        80      70      47         0
2027-02-06        74      68      22         0
Overflow room-nights: 5   cost: Rs 47,500
Guests housed: 274   exceptions rows: 95
```

(Rooms used per night in each hotel. CB has 80 rooms, PG 70, SS 54.)
On 4 Feb 209 stays want a room but only 204 exist, so 5 one-night stays go to the
overflow hotel.

## How the program works

1. **Clean** each row: read the dates, yes/no answers, cancelled status, duplicates.
2. **Roommates**: two people share a room only if each asked for the other.
3. **Overflow**: if a night has more stays than rooms, move the shortest stays to
   City Stay Margao. Speakers and people needing an accessible room are never moved.
4. **Rooms**: speakers first (venue hotel, alone), then accessible guests, then
   everyone else. Prefer a hotel where a colleague already is.
5. **Write** the files and print the summary.

My choices on unclear things are in `DECISIONS.md`.
