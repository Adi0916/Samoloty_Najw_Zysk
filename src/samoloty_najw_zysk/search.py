import random
from .moves import shift,insert_loop,detour,remove_subsequence
from .validation import objective,validate
from .initial import construct
from .models import FlightSchedule

def sample_neighbor(problem,schedule,rng):
    fs=schedule.flights; n=len(fs)
    kind=rng.randrange(4) if n else 1
    if kind==0:return shift(problem,schedule,rng.randrange(n),rng.choice(tuple(range(-8,0))+tuple(range(1,9))))
    if kind==1:
        i=rng.randrange(n+1); a=problem.hub if i==0 else fs[i-1].destination
        via=[r.destination for r in problem.outgoing[a] if (r.destination,a) in problem.routes]
        return insert_loop(problem,schedule,i,rng.choice(via)) if via else None
    if kind==2:
        i=rng.randrange(n); f=fs[i]; via=[r.destination for r in problem.outgoing[f.origin] if (r.destination,f.destination) in problem.routes]
        return detour(problem,schedule,i,rng.choice(via)) if via else None
    i=rng.randrange(n); j=rng.randrange(i,n)
    return remove_subsequence(problem,schedule,i,j)

def local_search(problem,start,iterations=600,samples=24,seed=42,progress=lambda s:None):
    validate(problem,start); rng=random.Random(seed); current=start; value=objective(problem,current); history=[value]
    for k in range(iterations):
        best=current; best_value=value
        for _ in range(samples):
            cand=sample_neighbor(problem,current,rng)
            if cand is None:continue
            v=objective(problem,cand)
            if v>best_value:best,best_value=cand,v
        current,value=best,best_value; history.append(value)
        if (k+1)%100==0:progress(f'Heurystyka: {k+1}/{iterations}')
    return current,history

def solve_heuristic(problem,iterations=600,samples=24,seed=42,progress=lambda s:None):
    starts={'distance':construct(problem,'distance'),'ratio':construct(problem,'ratio')}
    starts['empty']=FlightSchedule()
    starts['profit_time']=construct(problem,'profit_time')
    runs={name:local_search(problem,s,iterations,samples,seed+{"distance":0,"ratio":1,"empty":2,"profit_time":3}[name],progress) for name,s in starts.items()}
    best=max((r[0] for r in runs.values()),key=lambda s:objective(problem,s))
    return best,starts,runs
