# courierlite/models.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Tuple

# Mixins
class Identifiable:
    def get_id(self) -> str:
        raise NotImplementedError

class Printable:
    def to_row(self) -> Tuple:
        raise NotImplementedError

# Domain models
@dataclass
class Hub(Identifiable, Printable):
    hub_id: str
    hub_name: str
    campus: str

    def get_id(self) -> str:
        return self.hub_id

    def to_row(self) -> Tuple[str, str, str]:
        return (self.hub_id, self.hub_name, self.campus)

    def __repr__(self) -> str:
        return f"Hub({self.hub_id})"

@dataclass
class Parcel(Identifiable, Printable):
    parcel_id: str
    recipient: str
    priority: str  # EXPRESS or NORMAL (always uppercase)
    hub_id: str
    destination: str
    weight_kg: float

    def get_id(self) -> str:
        return self.parcel_id

    def to_row(self) -> Tuple:
        return (self.parcel_id, self.recipient, self.priority, self.hub_id, self.destination, self.weight_kg)

    def __repr__(self) -> str:
        return f"Parcel({self.parcel_id},{self.priority},{self.weight_kg})"

@dataclass
class Rider(Identifiable, Printable):
    rider_id: str
    name: str
    max_load_kg: float
    home_hub_id: str

    def get_id(self) -> str:
        return self.rider_id

    def to_row(self) -> Tuple:
        return (self.rider_id, self.name, self.max_load_kg, self.home_hub_id)

    def __repr__(self) -> str:
        return f"Rider({self.rider_id},{self.home_hub_id},{self.max_load_kg})"

# Bonus: PickupPoint and three unique pickup classes
@dataclass
class PickupPoint(Identifiable, Printable):
    pickup_id: str
    hub_id: str
    label: str
    base_priority_bias: int = 0

    def get_id(self) -> str:
        return self.pickup_id

    def to_row(self) -> Tuple:
        return (self.pickup_id, self.label, self.hub_id, self.base_priority_bias)

    def __repr__(self) -> str:
        return f"PickupPoint({self.pickup_id},{self.base_priority_bias})"

# Three unique pickups for personalization (defaults)
@dataclass
class KioskNova(PickupPoint):
    base_priority_bias: int = 1

@dataclass
class LockerQuill(PickupPoint):
    base_priority_bias: int = 0

@dataclass
class DeskHaven(PickupPoint):
    base_priority_bias: int = -1
