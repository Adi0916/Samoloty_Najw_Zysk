from dataclasses import dataclass


@dataclass(frozen=True)
class Airport:
    code: str
    name: str
    airport_type: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class Route:
    origin: str
    destination: str
    distance_km: float
    duration_slots: int
    variable_cost_grosz: int
    airport_activity: int


@dataclass(frozen=True)
class MarketData:
    demand: tuple[int, ...]
    ticket_price_grosz: tuple[int, ...]
    profit_grosz: tuple[int, ...]


@dataclass(frozen=True)
class Parameters:
    horizon_slots: int = 2880
    turnaround_slots: int = 8
    slot_length_hours: float = 0.25
    aircraft_capacity: int = 180
    maximum_range_km: float = 6150
    cruise_speed_kmh: float = 680
    fuel_burn_liters_per_hour: float = 2400
    fuel_price_grosz_per_liter: int = 580
    crew_cost_grosz: int = 45_000_000


@dataclass(frozen=True)
class Problem:
    hub: str
    airports: dict[str, Airport]
    routes: dict[tuple[str, str], Route]
    market: dict[tuple[str, str], MarketData]
    outgoing: dict[str, tuple[Route, ...]]
    live_aircraft_states: int = 0
    parameters: Parameters = Parameters()


@dataclass(frozen=True)
class Flight:
    origin: str
    destination: str
    departure_slot: int


@dataclass(frozen=True)
class FlightSchedule:
    flights: tuple[Flight, ...] = ()

    def __len__(self) -> int:
        return len(self.flights)
