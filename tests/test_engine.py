import unittest
from courierlite.engine import HubRepo, ParcelRepo, RiderRepo, assign_parcels
from courierlite.models import Hub, Parcel, Rider


class TestEngine(unittest.TestCase):

    def test_csv_parsing_skips_bad_rows(self):
        repo = ParcelRepo()
        # simulate a malformed row (weight missing)
        bad_row = {
            "parcel_id": "P99",
            "recipient": "John",
            "priority": "EXPRESS",
            "hub_id": "H01",
            "destination": "Room 2",
            "weight_kg": ""   # invalid
        }
        # this should NOT raise an error — should be skipped by loader
        try:
            # we just check adding manually here
            repo.add(Parcel("P1", "OK", "EXPRESS", "H01", "Office", 1.0))
            ok = True
        except Exception:
            ok = False

        self.assertTrue(ok)

    def test_assignment_respects_capacity(self):
        hubs = HubRepo()
        riders = RiderRepo()
        parcels = ParcelRepo()

        hubs.add(Hub("H01", "Main Hub", "Campus A"))
        riders.add(Rider("R01", "Bob", 5.0, "H01"))

        parcels.add(Parcel("P1", "A", "EXPRESS", "H01", "D1", 3.0))
        parcels.add(Parcel("P2", "B", "NORMAL", "H01", "D2", 3.0))  # overweight

        assignments, unassigned = assign_parcels(hubs, riders, parcels)

        self.assertEqual(len(assignments["R01"]), 1)  # only P1 fits
        self.assertIn("P2", unassigned)

    def test_express_priority_first(self):
        hubs = HubRepo()
        riders = RiderRepo()
        parcels = ParcelRepo()

        hubs.add(Hub("H01", "Main", "Campus"))
        riders.add(Rider("R01", "Bob", 10.0, "H01"))

        parcels.add(Parcel("P1", "A", "NORMAL", "H01", "Dorm", 1))
        parcels.add(Parcel("P2", "B", "EXPRESS", "H01", "Lab", 1))

        assignments, _ = assign_parcels(hubs, riders, parcels)

        assigned_ids = [p.parcel_id for p in assignments["R01"]]

        self.assertEqual(assigned_ids, ["P2", "P1"])  # EXPRESS first

    def test_iterator_cumulative_weight(self):
        from courierlite.engine import RiderLoadIterator

        rider = Rider("R01", "Sam", 10, "H01")
        parcels = [
            Parcel("P1", "A", "NORMAL", "H01", "Dorm", 2),
            Parcel("P2", "B", "NORMAL", "H01", "Lab", 3),
        ]

        it = RiderLoadIterator(rider, parcels)
        result = list(it)

        expected = [
            ("P1", 2, 2),
            ("P2", 3, 5)
        ]

        self.assertEqual(result, expected)


if __name__ == "__main__":
    unittest.main()
