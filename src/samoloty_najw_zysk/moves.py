from .models import Flight,FlightSchedule
from .validation import validate

def repair(problem,flights):
    ready=0; current=problem.hub; out=[]; p=problem.params
    for f in flights:
        if f.origin!=current or f.key not in problem.routes: return None
        s=max(ready,f.departure_slot); end=s+problem.routes[f.key].duration_slots
        if s>=p.horizon_slots or end>p.horizon_slots: return None
        out.append(Flight(f.origin,f.destination,s)); current=f.destination; ready=end+p.turnaround_slots
    if current!=problem.hub:return None
    result=FlightSchedule(tuple(out)); validate(problem,result); return result

def shift(problem,schedule,i,delta):
    fs=list(schedule.flights)
    if not 0<=i<len(fs) or not 1<=abs(delta)<=8:return None
    f=fs[i]; ready=0 if i==0 else fs[i-1].departure_slot+problem.routes[fs[i-1].key].duration_slots+problem.params.turnaround_slots
    if f.departure_slot+delta<ready:return None
    fs[i]=Flight(f.origin,f.destination,f.departure_slot+delta)
    return repair(problem,fs)

def insert_loop(problem,schedule,i,via):
    fs=list(schedule.flights)
    if not 0<=i<=len(fs):return None
    a=problem.hub if i==0 else fs[i-1].destination
    if (a,via) not in problem.routes or (via,a) not in problem.routes:return None
    ready=0 if i==0 else fs[i-1].departure_slot+problem.routes[fs[i-1].key].duration_slots+problem.params.turnaround_slots
    return repair(problem,fs[:i]+[Flight(a,via,ready),Flight(via,a,ready)]+fs[i:])

def detour(problem,schedule,i,via):
    fs=list(schedule.flights)
    if not 0<=i<len(fs):return None
    f=fs[i]
    if (f.origin,via) not in problem.routes or (via,f.destination) not in problem.routes:return None
    return repair(problem,fs[:i]+[Flight(f.origin,via,f.departure_slot),Flight(via,f.destination,f.departure_slot)]+fs[i+1:])

def remove_subsequence(problem,schedule,i,j):
    fs=list(schedule.flights)
    if not 0<=i<=j<len(fs):return None
    a,b=fs[i].origin,fs[j].destination
    if a==b: replacement=[]
    elif (a,b) in problem.routes: replacement=[Flight(a,b,fs[i].departure_slot)]
    else:return None
    return repair(problem,fs[:i]+replacement+fs[j+1:])
