# courierlite/engine.py
from __future__ import annotations
import csv
import logging
from pathlib import Path
from typing import Dict, List, Tuple, Set, Iterable, Callable
from dataclasses import dataclass
from .models import Hub, Parcel, Rider, PickupPoint, KioskNova, LockerQuill, DeskHaven

# -----------------------
# Exceptions
# -----------------------
class DataFormatError(Exception):
    pass

class DomainRuleError(Exception):
    pass

# -----------------------
# Repositories
# -----------------------
class BaseRepo:
    def __init__(self):
        self._by_id: Dict[str, object] = {}

    def add(self, obj):
        self._by_id[obj.get_id()] = obj

    def get(self, id_: str):
        return self._by_id.get(id_)

    def all(self) -> List[object]:
        return list(self._by_id.values())

    def exists(self, id_: str) -> bool:
        return id_ in self._by_id

    def ids(self) -> Set[str]:
        return set(self._by_id.keys())

class HubRepo(BaseRepo):
    pass

class ParcelRepo(BaseRepo):
    pass

class RiderRepo(BaseRepo):
    pass

class PickupRepo(BaseRepo):
    pass

# -----------------------
# CSV loading helpers
# -----------------------
def _open_csv(path: str):
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"{path} not found")
    return p.open(newline='', encoding='utf-8')

def load_hubs(path: str) -> HubRepo:
    repo = HubRepo()
    logger = logging.getLogger(__name__)
    with _open_csv(path) as fh:
        reader = csv.DictReader(fh)
        for i, row in enumerate(reader, start=1):
            try:
                hub_id = row['hub_id']
                repo.add(Hub(hub_id=hub_id, hub_name=row['hub_name'], campus=row['campus']))
            except Exception as exc:
                logger.warning("Skipping malformed hub row %d: %s", i, exc)
    logger.info("Loaded %d hubs from %s", len(repo.all()), path)
    return repo

def load_riders(path: str) -> RiderRepo:
    repo = RiderRepo()
    logger = logging.getLogger(__name__)
    with _open_csv(path) as fh:
        reader = csv.DictReader(fh)
        for i, row in enumerate(reader, start=1):
            try:
                rider_id = row['rider_id']
                max_load = float(row['max_load_kg'])
                repo.add(Rider(rider_id=rider_id, name=row['name'], max_load_kg=max_load, home_hub_id=row['home_hub_id']))
            except Exception as exc:
                logger.warning("Skipping malformed rider row %d: %s", i, exc)
    logger.info("Loaded %d riders from %s", len(repo.all()), path)
    return repo

def load_parcels(path: str) -> ParcelRepo:
    repo = ParcelRepo()
    logger = logging.getLogger(__name__)
    with _open_csv(path) as fh:
        reader = csv.DictReader(fh)
        for i, row in enumerate(reader, start=1):
            try:
                parcel_id = row['parcel_id']
                priority = row['priority'].strip().upper()
                if priority not in {"EXPRESS", "NORMAL"}:
                    logger.warning("Skipping parcel %s: unknown priority %r", parcel_id, row.get('priority'))
                    continue
                weight = float(row['weight_kg'])
                p = Parcel(parcel_id=parcel_id, recipient=row['recipient'], priority=priority,
                           hub_id=row['hub_id'], destination=row['destination'], weight_kg=weight)
                repo.add(p)
            except Exception as exc:
                logger.warning("Skipping malformed parcel row %d: %s", i, exc)
    logger.info("Loaded %d parcels from %s", len(repo.all()), path)
    return repo

def load_pickups(path: str | None, hubs: HubRepo) -> PickupRepo:
    """
    If path is None or missing, create three default pickups attached to existing hubs (round-robin).
    Otherwise read pickups.csv with header pickup_id,label,hub_id,base_priority_bias
    """
    logger = logging.getLogger(__name__)
    repo = PickupRepo()
    if path is None:
        # instantiate defaults and attach them to hubs round-robin
        hub_list = hubs.all()
        if not hub_list:
            logger.warning("No hubs; skipping default pickups creation.")
            return repo
        # use provided default classes
        defaults = [KioskNova, LockerQuill, DeskHaven]
        for idx, cls in enumerate(defaults):
            hub = hub_list[idx % len(hub_list)]
            obj = cls(pickup_id=cls.__name__, hub_id=hub.hub_id, label=cls.__name__)
            repo.add(obj)
        logger.info("Created %d default pickups", len(repo.all()))
        return repo

    # else load CSV
    try:
        with _open_csv(path) as fh:
            reader = csv.DictReader(fh)
            for i, row in enumerate(reader, start=1):
                try:
                    pid = row['pickup_id']
                    bias = int(row.get('base_priority_bias', 0))
                    obj = PickupPoint(pickup_id=pid, hub_id=row['hub_id'], label=row['label'], base_priority_bias=bias)
                    repo.add(obj)
                except Exception as exc:
                    logger.warning("Skipping malformed pickup row %d: %s", i, exc)
        logger.info("Loaded %d pickups from %s", len(repo.all()), path)
    except FileNotFoundError:
        logger.warning("Pickups file not found: %s. Creating defaults.", path)
        return load_pickups(None, hubs)
    return repo

# -----------------------
# Assignment logic
# -----------------------
from collections import defaultdict
import random

# student id checksum (preset for S24B13/039)
_STUDENT_ID = "S24B13/039"
_CHECKSUM = sum(ord(c) for c in _STUDENT_ID) % 97  # 69

def assign_parcels(hubs: HubRepo, riders: RiderRepo, parcels: ParcelRepo, pickups: PickupRepo | None = None
                  ) -> Tuple[Dict[str, List[Parcel]], Set[str]]:
    """
    Assign parcels to riders by hub, respecting max_load_kg.
    Returns (assignments, unassigned_set)
    """
    logger = logging.getLogger(__name__)
    assignments: Dict[str, List[Parcel]] = {r.get_id(): [] for r in riders.all()}
    unassigned: Set[str] = set()

    # group parcels by hub preserving input order
    hub_parcels: Dict[str, List[Parcel]] = {}
    for p in parcels.all():
        hub_parcels.setdefault(p.hub_id, []).append(p)

    rnd = random.Random(_CHECKSUM)

    for hub_id, plist in hub_parcels.items():
        # split into EXPRESS and NORMAL preserving order
        express = [p for p in plist if p.priority == "EXPRESS"]
        normal = [p for p in plist if p.priority == "NORMAL"]

        # apply pickup bias within same-priority group if pickups available
        def apply_bias_and_stable_order(group: List[Parcel]) -> List[Parcel]:
            if not pickups:
                return group
            # map pickup id found in destination token PICKUP:<id>
            def bias_of(parcel: Parcel) -> int:
                dest = parcel.destination or ""
                token = None
                if "PICKUP:" in dest:
                    # extract token after PICKUP:
                    try:
                        token = dest.split("PICKUP:")[1].split()[0].strip()
                    except Exception:
                        token = None
                if token and pickups.exists(token):
                    return getattr(pickups.get(token), "base_priority_bias", 0)
                elif token:
                    logger.warning("Unknown pickup id %s in parcel %s", token, parcel.parcel_id)
                    return 0
                return 0
            # stable sort by (-bias), preserving original order using enumerate index
            indexed = list(enumerate(group))
            indexed.sort(key=lambda it: (-bias_of(it[1]), it[0]))
            return [it[1] for it in indexed]

        express = apply_bias_and_stable_order(express)
        normal = apply_bias_and_stable_order(normal)

        # For NORMAL parcels, as tie-break among same bias we will use seeded shuffle to make student-specific.
        # We only shuffle the list; because previous step used a stable sort by bias/index, this shuffle
        # breaks ties deterministically.
        if normal:
            rnd.shuffle(normal)

        ordered = express + normal

        # find eligible riders for this hub
        hub_riders = sorted([r for r in riders.all() if r.home_hub_id == hub_id], key=lambda r: r.rider_id)
        if not hub_riders:
            logger.warning("No riders for hub %s; %d parcels unassigned", hub_id, len(ordered))
            unassigned.update(p.get_id() for p in ordered)
            continue

        remaining = {r.get_id(): r.max_load_kg for r in hub_riders}
        idx = 0
        n_riders = len(hub_riders)

        for parcel in ordered:
            assigned = False
            # try each rider in round-robin order starting from idx
            for trial in range(n_riders):
                cand_idx = (idx + trial) % n_riders
                cand = hub_riders[cand_idx]
                rid = cand.get_id()
                if parcel.weight_kg <= remaining[rid]:
                    assignments[rid].append(parcel)
                    remaining[rid] -= parcel.weight_kg
                    idx = (cand_idx + 1) % n_riders  # next start is after the rider who received this parcel
                    assigned = True
                    break
            if not assigned:
                logger.warning("Parcel %s could not be assigned (hub %s).", parcel.parcel_id, hub_id)
                unassigned.add(parcel.parcel_id)

    logger.info("Assignment complete. Assigned to %d riders, %d unassigned parcels.",
                sum(len(v) for v in assignments.values()), len(unassigned))
    return assignments, unassigned

# -----------------------
# Iterator & generator utilities
# -----------------------
class RiderLoadIterator:
    def __init__(self, rider: Rider, parcels: List[Parcel]):
        self.rider = rider
        self.parcels = list(parcels)
        self._idx = 0
        self._cum = 0.0

    def __iter__(self):
        return self

    def __next__(self):
        if self._idx >= len(self.parcels):
            raise StopIteration
        p = self.parcels[self._idx]
        self._cum += p.weight_kg
        self._idx += 1
        return (p.parcel_id, p.weight_kg, self._cum)

def express_then_normal(parcels_iter: Iterable[Parcel]):
    express = []
    normal = []
    for p in parcels_iter:
        if p.priority == "EXPRESS":
            express.append(p)
        else:
            normal.append(p)
    for p in express:
        yield p
    for p in normal:
        yield p

def heavy_first(threshold_kg: float) -> Callable[[Iterable[Parcel]], Iterable[Parcel]]:
    def transformer(parcels_iter: Iterable[Parcel]):
        heavy = []
        light = []
        for p in parcels_iter:
            if p.weight_kg >= threshold_kg:
                heavy.append(p)
            else:
                light.append(p)
        for p in heavy:
            yield p
        for p in light:
            yield p
    return transformer
