from dataclasses import dataclass


@dataclass(frozen=True)
class Airport:
    code: str
    name: str


@dataclass
class Route:
    origin: str
    destination: str
    distance_km: float
    operating_cost: float

@dataclass
class Flight:
    origin: str
    destination: str
    departure_slot: int


@dataclass
class FlightSchedule:
    flights: list[Flight]

    def __len__(self):
        return len(self.flights)