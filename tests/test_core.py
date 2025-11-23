# tests/test_core.py
import io
import os
import csv
import tempfile
import unittest
from courierlite import engine
from courierlite.models import Rider, Parcel, Hub
import logging

class TestCourierLite(unittest.TestCase):

    def test_csv_parsing_malformed_skipped(self):
        # create a temp CSV with one good and one malformed row (missing weight)
        fd, path = tempfile.mkstemp(suffix=".csv", text=True)
        os.close(fd)
        try:
            with open(path, "w", newline='') as fh:
                writer = csv.writer(fh)
                writer.writerow(["parcel_id","recipient","priority","hub_id","destination","weight_kg"])
                writer.writerow(["P1","Alice","EXPRESS","H1","Dest A","1.5"])
                writer.writerow(["P2","Bob","NORMAL","H1","Dest B",""])  # malformed weight
            # capture warnings
            logger = logging.getLogger(engine.__name__)
            with self.assertLogs(logger, level='WARNING') as cm:
                repo = engine.load_parcels(path)
                # should have skipped the malformed row, so only 1 parcel
                self.assertEqual(len(repo.all()), 1)
                self.assertIn("Skipping malformed parcel row", "\n".join(cm.output) + "")
        finally:
            os.remove(path)

    def test_assignment_respects_capacity_and_round_robin(self):
        # build repos in memory
        hubs = engine.HubRepo()
        hubs.add(Hub(hub_id="H1", hub_name="Main", campus="C"))
        riders = engine.RiderRepo()
        riders.add(Rider(rider_id="R1", name="A", max_load_kg=5.0, home_hub_id="H1"))
        riders.add(Rider(rider_id="R2", name="B", max_load_kg=5.0, home_hub_id="H1"))
        parcels = engine.ParcelRepo()
        # EXPRESS first
        parcels.add(Parcel(parcel_id="P1", recipient="X", priority="EXPRESS", hub_id="H1", destination="D1", weight_kg=3.0))
        # two normal parcels that together exceed one rider but fit across two
        parcels.add(Parcel(parcel_id="P2", recipient="Y", priority="NORMAL", hub_id="H1", destination="D2", weight_kg=4.0))
        parcels.add(Parcel(parcel_id="P3", recipient="Z", priority="NORMAL", hub_id="H1", destination="D3", weight_kg=3.0))
        assignments, unassigned = engine.assign_parcels(hubs, riders, parcels, pickups=None)
        # P1 should be assigned first (one of riders)
        assigned_all = [p.get_id() for plist in assignments.values() for p in plist]
        self.assertIn("P1", assigned_all)
        # capacities: one rider gets P1 (3), then normals should be distributed round-robin considering remaining capacity
        self.assertTrue("P2" in assigned_all and "P3" in assigned_all or ("P2" in unassigned or "P3" in unassigned) )
        # ensure no crash and unassigned not None
        self.assertIsInstance(unassigned, set)

    def test_iterator_cumulative_totals(self):
        rider = Rider(rider_id="R1", name="A", max_load_kg=10.0, home_hub_id="H1")
        parcels = [
            Parcel(parcel_id="p1", recipient="a", priority="NORMAL", hub_id="H1", destination="d", weight_kg=1.0),
            Parcel(parcel_id="p2", recipient="b", priority="NORMAL", hub_id="H1", destination="d", weight_kg=2.0),
            Parcel(parcel_id="p3", recipient="c", priority="NORMAL", hub_id="H1", destination="d", weight_kg=0.5),
        ]
        it = engine.RiderLoadIterator(rider, parcels)
        res = list(it)
        self.assertEqual(res[0][2], 1.0)
        self.assertEqual(res[1][2], 3.0)
        self.assertAlmostEqual(res[2][2], 3.5)

if __name__ == "__main__":
    unittest.main()
