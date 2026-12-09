"""Kompatybilny punkt startowy: import + generowanie danych, bez radaru."""
from samoloty_najw_zysk.cli import main
if __name__=='__main__':
    import sys
    main(['prepare',*sys.argv[1:]])
