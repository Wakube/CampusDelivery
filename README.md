# CourierLite

Student ID: S24B13/039
Pickup types:
- KioskNova (base_priority_bias = +1)
- LockerQuill (base_priority_bias = 0)
- DeskHaven (base_priority_bias = -1)

Checksum (seed) = 69 (sum(ord(c) for c in student_id) % 97)

Tie-break: a seeded `random.Random(69)` is used to shuffle NORMAL parcels (deterministic per student) to break ties.

How to run:
1. Ensure Python 3.10+
2. Install nothing (standard library only).
3. Example:
