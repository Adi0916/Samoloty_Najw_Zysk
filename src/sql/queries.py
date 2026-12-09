"""Graf wyłącznie z zaobserwowanych skierowanych połączeń; ekonomia syntetyczna."""
import csv, math
from array import array
from pathlib import Path
from samoloty_najw_zysk.models import Airport, Parameters, Route, Market, Problem
from samoloty_najw_zysk.calculations import cents,haversine,operating_cost,multiplier

CATALOG=Path(__file__).resolve().parents[1]/'dane'/'lotniska_katalog.csv'
def load_catalog(path=CATALOG):
    airports={}
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            a=Airport(r['icao_code'].strip().upper(),r['airport_name'],r['type'],float(r['latitude']),float(r['longitude']),r['country_name'])
            if a.type in ('large_airport','medium_airport') and len(a.code)==4 and -90<=a.latitude<=90 and -180<=a.longitude<=180: airports[a.code]=a
    return airports

def selected_airports(codes,hub,catalog=None):
    catalog = load_catalog() if catalog is None else catalog
    hub=hub.strip().upper(); codes=tuple(dict.fromkeys([hub]+[c.strip().upper() for c in codes if c.strip()]))
    if not 2<=len(codes)<=30: raise ValueError('Wybierz 2–30 lotnisk łącznie z bazą.')
    missing=set(codes)-catalog.keys()
    if missing: raise ValueError('Brak lotnisk dużych/średnich w katalogu: '+', '.join(sorted(missing)))
    return {c:catalog[c] for c in codes}

def build_problem(airports,hub,counts,days=30,params=None):
    p=params or Parameters()
    if days<=0 or hub not in airports: raise ValueError('Nieprawidłowy okres lub baza.')
    if p.horizon_slots<=0 or p.turnaround_slots<0 or p.slot_duration_h!=.25 or p.capacity<=0 or p.avg_speed_kmh<=0: raise ValueError('Nieprawidłowe parametry modelu.')
    routes={}; market={}; outgoing={a:[] for a in airports}
    mults=[multiplier(s) for s in range(p.horizon_slots)]
    for (a,b),n in sorted(counts.items()):
        if n<=0 or a==b or a not in airports or b not in airports: continue
        d=haversine(airports[a],airports[b])
        if not 0<d<=p.max_range_km: continue
        t=d/p.avg_speed_kmh; frequency=n/days
        r=Route(a,b,d,max(1,math.ceil(t/p.slot_duration_h)),t,cents(p.fuel_burn_lh*p.fuel_price_pln_l*t),cents(operating_cost(airports[a],airports[b],d,t,p)),n,frequency)
        routes[r.key]=r; outgoing[a].append(r)
        base=95+min(60,p.demand_bonus_per_daily_flight*frequency); base_price=220+.42*round(d,2)
        demand=array('I'); price=array('q'); profit=array('q')
        for m in mults:
            q=max(0,round(base*m)); v=cents(base_price*(.85+.20*m))
            demand.append(q); price.append(v); profit.append(min(p.capacity,q)*v-r.cost_cents)
        market[r.key]=Market(demand,price,profit)
    return Problem(p,hub,airports,routes,market,{a:tuple(rs) for a,rs in outgoing.items()})
