from .models import Flight,FlightSchedule
from .validation import validate

def solve_exact(problem):
    p=problem.params; H=p.horizon_slots; hub=problem.hub
    values={a:[None]*(H+1) for a in problem.airports}
    choices={a:[None]*H for a in problem.airports}
    values[hub][H]=0
    outgoing=problem.outgoing; market=problem.market
    for s in range(H-1,-1,-1):
        for a in problem.airports:
            best=values[a][s+1]; choice=None
            for r in outgoing[a]:
                arrival=s+r.duration_slots
                if arrival>H: continue
                ready=arrival+p.turnaround_slots
                future=values[r.destination][ready] if ready<=H else (0 if r.destination==hub else None)
                if future is None: continue
                score=market[r.key].profit_cents[s]+future
                if best is None or score>best: best=score; choice=r
            values[a][s]=best; choices[a][s]=choice
    flights=[]; a=hub; s=0
    while s<H:
        r=choices[a][s]
        if r is None: s+=1; continue
        flights.append(Flight(a,r.destination,s)); a=r.destination; s+=r.duration_slots+p.turnaround_slots
    result=FlightSchedule(tuple(flights)); validate(problem,result)
    return result
