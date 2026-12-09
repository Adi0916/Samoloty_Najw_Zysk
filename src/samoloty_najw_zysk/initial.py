from .models import Flight,FlightSchedule
from .validation import validate

def fastest_returns(problem):
    hub=problem.hub; gap=problem.params.turnaround_slots
    # Najszybsza prosta ścieżka powrotu z maksymalnie trzema lotami.
    def paths(a,visited,depth):
        if a==hub: yield (0,()); return
        if depth==0: return
        for r in problem.outgoing[a]:
            b=r.destination
            if b in visited: continue
            for t,tail in paths(b,visited|{b},depth-1):
                yield (r.duration_slots+(gap+t if tail else 0),(r,)+tail)
    return {a:min(paths(a,{a},3),key=lambda x:x[0],default=None) for a in problem.airports}

def construct(problem,method='distance'):
    if method in ('profit_time','ratio_repeat','time_repeat'):
        return construct_repeated(problem,method)
    if method not in ('distance','ratio'): raise ValueError('Nieznana metoda inicjalizacji.')
    p=problem.params; hub=problem.hub; returns=fastest_returns(problem)
    current=hub; ready=0; visited={hub}; flights=[]; back=()
    while ready<p.horizon_slots:
        candidates=[r for r in problem.outgoing[current] if r.destination not in visited]
        def score(r):
            return r.distance_km if method=='distance' else problem.market[r.key].profit_cents[ready]/max(1,r.cost_cents)
        for r in sorted(candidates,key=score,reverse=True):
            ret=returns[r.destination]; next_ready=ready+r.duration_slots+p.turnaround_slots
            if ret is None or next_ready+ret[0]>p.horizon_slots: continue
            flights.append(Flight(current,r.destination,ready)); current=r.destination; ready=next_ready; visited.add(current); back=ret[1]; break
        else: break
    for r in back:
        flights.append(Flight(r.origin,r.destination,ready)); ready+=r.duration_slots+p.turnaround_slots
    result=FlightSchedule(tuple(flights)); validate(problem,result); return result


# Rozszerzenie: dopuszczamy powtórne wizyty; oryginalne metody pozostają bez zmian.
def construct_repeated(problem, method='profit_time', lookahead_slots=32):
    from .validation import objective
    p=problem.params; H=p.horizon_slots; gap=p.turnaround_slots; hub=problem.hub
    returns=fastest_returns(problem); current=hub; ready=0; flights=[]
    best=FlightSchedule(); best_value=0; prefix_value=0
    while ready<H:
        candidates=[]
        for r in problem.outgoing[current]:
            ret=returns[r.destination]
            if ret is None: continue
            # Samolot po ostatnim lądowaniu w bazie nie wymaga dalszej obsługi.
            latest=H-r.duration_slots-(gap+ret[0] if ret[1] else 0)
            window=lookahead_slots if method=='profit_time' else 0
            for s in range(ready,min(ready+window,latest,H-1)+1):
                gain=problem.market[r.key].profit_cents[s]
                if gain<=0: continue
                score=gain/max(1,r.cost_cents) if method=='ratio_repeat' else gain/(s-ready+r.duration_slots+gap)
                candidates.append((score,gain,-s,r,s,ret[1]))
        if not candidates: break
        _,gain,_,r,s,back=max(candidates,key=lambda x:x[:3])
        flights.append(Flight(r.origin,r.destination,s)); prefix_value+=gain
        current=r.destination; ready=s+r.duration_slots+gap
        # Po każdym kroku zapamiętujemy najlepsze domknięte rozwiązanie,
        # również jeśli wymuszony powrót jest stratny.
        suffix=[]; t=ready; val=prefix_value
        for rr in back:
            suffix.append(Flight(rr.origin,rr.destination,t)); val+=problem.market[rr.key].profit_cents[t]
            t+=rr.duration_slots+gap
        if val>best_value:
            best=FlightSchedule(tuple(flights+suffix));best_value=val
    validate(problem,best);return best
