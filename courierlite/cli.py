# courierlite/cli.py
from __future__ import annotations
import argparse
import logging
import logging.config
import os
from pathlib import Path
from .engine import load_hubs, load_parcels, load_riders, load_pickups, assign_parcels, RiderLoadIterator, express_then_normal, heavy_first
from .models import Rider

HERE = Path(__file__).resolve().parent

def setup_logging():
    conf = HERE / "logging.conf"
    if conf.exists():
        logging.config.fileConfig(str(conf), disable_existing_loggers=False)
    else:
        # fallback basic config
        logging.basicConfig(level=logging.INFO)

def print_table(assignments, riders_repo):
    # print per rider: rider_id | total_load | #parcels | first_3_destinations
    rows = []
    for r in sorted(riders_repo.all(), key=lambda x: x.rider_id):
        rid = r.get_id()
        parcels = assignments.get(rid, [])
        total = sum(p.weight_kg for p in parcels)
        first3 = ", ".join(p.destination for p in parcels[:3])
        rows.append((rid, f"{total:.2f}", len(parcels), first3))
    # simple column layout
    print("Rider | total_load | #parcels | first_3_destinations")
    print("-" * 70)
    for row in rows:
        print(f"{row[0]:6} | {row[1]:10} | {row[2]:8} | {row[3]}")

def main(argv=None):
    setup_logging()
    logger = logging.getLogger(__name__)
    parser = argparse.ArgumentParser(prog="courierlite")
    parser.add_argument("--hubs", required=True)
    parser.add_argument("--parcels", required=True)
    parser.add_argument("--riders", required=True)
    parser.add_argument("--pickups", required=False, default=None)
    parser.add_argument("--assign", action="store_true")
    parser.add_argument("--threshold", type=float, default=2.0)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--rider", type=str, default=None, help="Show preview for this rider only")
    args = parser.parse_args(argv)

    # create logs dir if needed
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)

    logger.info("Loading data...")
    hubs = load_hubs(args.hubs)
    riders = load_riders(args.riders)
    parcels = load_parcels(args.parcels)
    pickups = load_pickups(args.pickups, hubs)

    if args.assign:
        assignments, unassigned = assign_parcels(hubs, riders, parcels, pickups)
        print_table(assignments, riders)
        if unassigned:
            print("\nUnassigned parcels (sorted):")
            for pid in sorted(unassigned):
                print(pid)
    # preview
    if args.preview:
        # preview order: apply express_then_normal then heavy_first(threshold)
        th = args.threshold
        transformer = heavy_first(th)
        # iterate for specific rider or all
        target_riders = [riders.get(args.rider)] if args.rider else riders.all()
        for r in target_riders:
            if r is None:
                logger.warning("Rider %s not found for preview", args.rider)
                continue
            # get parcels at rider's home hub
            hub_parcels = [p for p in parcels.all() if p.hub_id == r.home_hub_id]
            pipeline = transformer(express_then_normal(hub_parcels))
            print(f"\nPreview for rider {r.get_id()} (home hub {r.home_hub_id}):")
            it = RiderLoadIterator(r, list(pipeline))
            for pid, w, cum in it:
                print(f"  {pid:8} | {w:.2f} kg | cum: {cum:.2f} kg")

if __name__ == "__main__":
    main()
