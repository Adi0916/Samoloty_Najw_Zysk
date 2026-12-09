from dataclasses import dataclass
from array import array

@dataclass(frozen=True)
class Parameters:
    capacity: int = 180
    max_range_km: float = 6150
    avg_speed_kmh: float = 680
    fuel_burn_lh: float = 2400
    fuel_price_pln_l: float = 5.80
    slot_duration_h: float = .25
    horizon_slots: int = 2880
    turnaround_slots: int = 8
    fixed_crew_cost_pln: float = 450000
    demand_bonus_per_daily_flight: float = 0.625  # 15 per flight/hour; avoids saturation on 2h sample
    operating_hourly_pln: float = 1200
    operating_km_pln: float = .5

@dataclass(frozen=True)
class Airport:
    code: str
    name: str
    type: str
    latitude: float
    longitude: float
    country: str = ''

@dataclass(frozen=True)
class Route:
    origin: str
    destination: str
    distance_km: float
    duration_slots: int
    flight_time_h: float
    fuel_cents: int
    operating_cents: int
    history_count: int
    frequency_per_day: float
    @property
    def key(self): return (self.origin, self.destination)
    @property
    def cost_cents(self): return self.fuel_cents + self.operating_cents

@dataclass(frozen=True)
class Market:
    demand: array
    price_cents: array
    profit_cents: array

@dataclass(frozen=True)
class Flight:
    origin: str
    destination: str
    departure_slot: int
    @property
    def key(self): return (self.origin, self.destination)

@dataclass(frozen=True)
class FlightSchedule:
    flights: tuple[Flight, ...] = ()
    def __len__(self): return len(self.flights)

@dataclass
class Problem:
    params: Parameters
    hub: str
    airports: dict[str, Airport]
    routes: dict[tuple[str,str], Route]
    market: dict[tuple[str,str], Market]
    outgoing: dict[str, tuple[Route, ...]]
