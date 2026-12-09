import argparse,json
from pathlib import Path
from .pipeline import prepare,optimize,export_schedule,DATA_ROOT,DEFAULT_CODES
from .data_loader import latest_dataset,load_problem
from .validation import summary

def main(argv=None):
    parser=argparse.ArgumentParser(description='FlightOps BO2')
    sub=parser.add_subparsers(dest='command',required=True)
    prep=sub.add_parser('prepare');prep.add_argument('--hub',default='EPWA');prep.add_argument('--airports',nargs='+',default=list(DEFAULT_CODES))
    solve=sub.add_parser('solve');solve.add_argument('--data',type=Path);solve.add_argument('--method',choices=['exact','heuristic','profit_time','all'],default='all');solve.add_argument('--out',type=Path,default=Path('results'));solve.add_argument('--iterations',type=int,default=600)
    a=parser.parse_args(argv)
    if a.command=='prepare':
        folder,p=prepare(a.hub,a.airports,progress=print);print(f'{folder}: {len(p.routes)} tras');return
    p=load_problem(a.data or latest_dataset(DATA_ROOT));a.out.mkdir(parents=True,exist_ok=True)
    results={}
    for m in ('profit_time','heuristic','exact') if a.method=='all' else (a.method,):
        s=optimize(p,m,iterations=a.iterations,progress=print);export_schedule(p,s,a.out/f'{m}.csv');results[m]=summary(p,s)
    (a.out/'summary.json').write_text(json.dumps(results,indent=2),encoding='utf8');print(json.dumps(results,indent=2))
if __name__=='__main__':main()
