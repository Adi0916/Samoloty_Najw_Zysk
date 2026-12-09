from .models import FlightSchedule

def validate(problem, schedule):
    p=problem.params; current=problem.hub; ready=0
    for f in schedule.flights:
        if f.origin!=current or f.key not in problem.routes: raise ValueError(f'Niedozwolona trasa lub brak ciągłości: {f}')
        if type(f.departure_slot) is not int or not ready<=f.departure_slot<p.horizon_slots: raise ValueError(f'Niedozwolony slot: {f}')
        arrival=f.departure_slot+problem.routes[f.key].duration_slots
        if arrival>p.horizon_slots: raise ValueError('Lot poza horyzontem.')
        ready=arrival+p.turnaround_slots; current=f.destination
    if current!=problem.hub: raise ValueError('Brak powrotu do bazy.')
    return True

def objective(problem,schedule):
    return sum(problem.market[f.key].profit_cents[f.departure_slot] for f in schedule.flights)

def summary(problem,schedule):
    validate(problem,schedule)
    gross=objective(problem,schedule)
    return dict(flights=len(schedule),operating_profit_pln=gross/100,net_profit_pln=gross/100-problem.params.fixed_crew_cost_pln)
