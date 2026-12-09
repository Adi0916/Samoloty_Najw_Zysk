"""Trwały, atomowo publikowany snapshot modelu; eksport CSV służy analizie."""
import csv,json,os,tempfile,shutil
from array import array
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4
from .models import Airport,Parameters,Route,Market,Problem
from .calculations import cents

def write_csv(path,fields,rows):
    with Path(path).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,delimiter=';');w.writeheader();w.writerows(rows)

def save_dataset(problem,root,metadata):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    name='model-'+uuid4().hex; stage=Path(tempfile.mkdtemp(prefix='.stage-',dir=root)); p=problem.params
    try:
        write_csv(stage/'parametry_ogolne.csv',list(asdict(p)),[asdict(p)])
        write_csv(stage/'lotniska.csv',['icao_code','airport_name','type','country_name','latitude','longitude','is_hub'],(dict(icao_code=a.code,airport_name=a.name,type=a.type,country_name=a.country,latitude=a.latitude,longitude=a.longitude,is_hub=int(a.code==problem.hub)) for a in problem.airports.values()))
        write_csv(stage/'trasy.csv',['origin_icao','dest_icao','distance_km','flight_time_h','flight_time_slots','fuel_cost','other_op_cost','history_count','frequency_per_day'],(dict(origin_icao=r.origin,dest_icao=r.destination,distance_km=r.distance_km,flight_time_h=r.flight_time_h,flight_time_slots=r.duration_slots,fuel_cost=r.fuel_cents/100,other_op_cost=r.operating_cents/100,history_count=r.history_count,frequency_per_day=r.frequency_per_day) for r in problem.routes.values()))
        write_csv(stage/'sloty.csv',['slot_id','time_h','day','day_of_week','hour_of_day'],(dict(slot_id=s,time_h=s/4,day=s//96+1,day_of_week=s//96%7+1,hour_of_day=f'{s%96//4:02d}:{s%4*15:02d}') for s in range(p.horizon_slots)))
        write_csv(stage/'popyt_i_ceny.csv',['origin_icao','dest_icao','slot_id','demand','ticket_price'],(dict(origin_icao=a,dest_icao=b,slot_id=s,demand=m.demand[s],ticket_price=f'{m.price_cents[s]/100:.2f}') for (a,b),m in problem.market.items() for s in range(p.horizon_slots)))
        write_csv(stage/'potencjalny_zysk.csv',['origin_icao','dest_icao','slot_id','served_pax','revenue','variable_cost','slot_profit'],(dict(origin_icao=a,dest_icao=b,slot_id=s,served_pax=min(p.capacity,m.demand[s]),revenue=f'{min(p.capacity,m.demand[s])*m.price_cents[s]/100:.2f}',variable_cost=f'{problem.routes[a,b].cost_cents/100:.2f}',slot_profit=f'{m.profit_cents[s]/100:.2f}') for (a,b),m in problem.market.items() for s in range(p.horizon_slots)))
        (stage/'metadata.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf8')
        # Walidacja plików przez niezależny odczyt przed publikacją.
        load_problem(stage)
        final=root/name;stage.rename(final)
        pointer=root/('.latest-'+uuid4().hex);pointer.write_text(name,encoding='utf8');os.replace(pointer,root/'LATEST')
        return final
    finally:
        if stage.exists():shutil.rmtree(stage)

def rows(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:yield from csv.DictReader(f,delimiter=';')

def load_problem(folder):
    folder=Path(folder)
    raw=list(rows(folder/'parametry_ogolne.csv'))
    if len(raw)!=1:raise ValueError('Nieprawidłowe parametry.')
    defaults=asdict(Parameters());p=Parameters(**{k:type(v)(raw[0][k]) for k,v in defaults.items()})
    if p.horizon_slots<=0 or p.turnaround_slots<0 or p.capacity<=0 or p.avg_speed_kmh<=0 or p.slot_duration_h!=.25:raise ValueError('Błędne parametry.')
    airports={}; hubs=[]
    for x in rows(folder/'lotniska.csv'):
        a=Airport(x['icao_code'],x['airport_name'],x['type'],float(x['latitude']),float(x['longitude']),x['country_name'])
        if a.code in airports or not(-90<=a.latitude<=90 and -180<=a.longitude<=180):raise ValueError('Błędne lotnisko.')
        airports[a.code]=a
        if x['is_hub']=='1':hubs.append(a.code)
    if len(hubs)!=1:raise ValueError('Wymagana dokładnie jedna baza.')
    if [int(x['slot_id']) for x in rows(folder/'sloty.csv')]!=list(range(p.horizon_slots)):raise ValueError('Niekompletne sloty.')
    routes={};market={};outgoing={a:[] for a in airports};H=p.horizon_slots
    for x in rows(folder/'trasy.csv'):
        r=Route(x['origin_icao'],x['dest_icao'],float(x['distance_km']),int(x['flight_time_slots']),float(x['flight_time_h']),cents(x['fuel_cost']),cents(x['other_op_cost']),int(x['history_count']),float(x['frequency_per_day']))
        if r.key in routes or r.origin not in airports or r.destination not in airports or r.origin==r.destination or not 0<r.distance_km<=p.max_range_km or r.duration_slots<=0 or r.history_count<=0 or not r.frequency_per_day>0 or min(r.fuel_cents,r.operating_cents)<0:raise ValueError('Niedozwolona trasa.')
        routes[r.key]=r;outgoing[r.origin].append(r);market[r.key]=Market(array('I',[0])*H,array('q',[-1])*H,array('q',[0])*H)
    for x in rows(folder/'popyt_i_ceny.csv'):
        key=(x['origin_icao'],x['dest_icao']);s=int(x['slot_id']);q=int(x['demand']);v=cents(x['ticket_price'])
        if key not in market or not 0<=s<H or q<0 or v<0 or market[key].price_cents[s]!=-1:raise ValueError('Błędny lub powielony rekord popytu.')
        m=market[key];m.demand[s]=q;m.price_cents[s]=v;m.profit_cents[s]=min(p.capacity,q)*v-routes[key].cost_cents
    if any(-1 in m.price_cents for m in market.values()):raise ValueError('Brak danych rynkowych.')
    # Jeśli dołączono tabelę zysków, kontrolujemy niezależnie wszystkie jej pola.
    profit_path=folder/'potencjalny_zysk.csv'
    if profit_path.exists():
        seen={key:bytearray(H) for key in market}
        for x in rows(profit_path):
            key=(x['origin_icao'],x['dest_icao']); s=int(x['slot_id'])
            if key not in market or not 0<=s<H or seen[key][s]:raise ValueError('Błędny lub powielony rekord zysku.')
            m=market[key]; q=min(p.capacity,m.demand[s]); rev=q*m.price_cents[s]; cost=routes[key].cost_cents
            if (int(x['served_pax']),cents(x['revenue']),cents(x['variable_cost']),cents(x['slot_profit']))!=(q,rev,cost,m.profit_cents[s]):raise ValueError('Niespójna tabela zysków.')
            seen[key][s]=1
        if any(0 in flags for flags in seen.values()):raise ValueError('Niekompletna tabela zysków.')
    return Problem(p,hubs[0],airports,routes,market,{a:tuple(rs) for a,rs in outgoing.items()})

def latest_dataset(root):
    root=Path(root);name=(root/'LATEST').read_text(encoding='utf8').strip()
    if not name.startswith('model-') or Path(name).name!=name:raise ValueError('Niepoprawny wskaźnik LATEST.')
    return root/name
