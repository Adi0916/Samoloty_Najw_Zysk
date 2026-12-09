from datetime import datetime,timezone
from pathlib import Path
from sql.api_client import OpenSkyClient
from sql.database import WORK_DIR,DB_PATH
from sql.etl import import_history,history_window
from sql.queries import selected_airports,build_problem
from .data_loader import save_dataset,load_problem,write_csv
from .exact import solve_exact
from .search import solve_heuristic
from .validation import summary,validate

DATA_ROOT=WORK_DIR/'datasets_2h'
DEFAULT_CODES=('EPWA','EPKK','EDDF','EHAM')

def prepare(hub,codes,client=None,window=None,db_path=DB_PATH,root=DATA_ROOT,progress=lambda s:None,params=None):
    hub=hub.strip().upper(); airports=selected_airports(codes,hub);window=window or history_window()
    client=client if client is not None else OpenSkyClient()
    counts=import_history(client,airports,window,db_path,progress)
    progress('Budowanie grafu i parametrów ekonomicznych…')
    problem=build_problem(airports,hub,counts,window.days,params)
    metadata=dict(source='OpenSky /flights/all',begin_utc=datetime.fromtimestamp(window.begin,timezone.utc).isoformat(),end_utc_exclusive=datetime.fromtimestamp(window.end,timezone.utc).isoformat(),days=window.days,history_hours=window.hours,airports=list(airports),routes=len(problem.routes),history_counts=sum(counts.values()),economics='synthetic',created_at=datetime.now(timezone.utc).isoformat())
    progress('Eksport i walidacja CSV…')
    folder=save_dataset(problem,root,metadata)
    return folder,load_problem(folder)

def optimize(problem,method='exact',iterations=600,samples=24,seed=42,progress=lambda s:None):
    if method=='exact':progress('Programowanie dynamiczne…');return solve_exact(problem)
    if method=='heuristic':return solve_heuristic(problem,iterations,samples,seed,progress)[0]
    if method=='profit_time':
        from .initial import construct
        return construct(problem,'profit_time')
    raise ValueError('Nieznana metoda.')

def export_schedule(problem,schedule,path):
    validate(problem,schedule);p=problem.params
    write_csv(path,['origin_icao','dest_icao','departure_slot','arrival_slot','served_pax','ticket_price','profit_pln'],(dict(origin_icao=f.origin,dest_icao=f.destination,departure_slot=f.departure_slot,arrival_slot=f.departure_slot+problem.routes[f.key].duration_slots,served_pax=min(p.capacity,problem.market[f.key].demand[f.departure_slot]),ticket_price=problem.market[f.key].price_cents[f.departure_slot]/100,profit_pln=problem.market[f.key].profit_cents[f.departure_slot]/100) for f in schedule.flights))
