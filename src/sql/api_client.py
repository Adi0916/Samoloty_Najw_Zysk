"""Minimalny klient historii OpenSky. Bez pobierania state vectors."""
import os
import time
import requests

BASE_URL = 'https://opensky-network.org/api'
TOKEN_URL = 'https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token'

class OpenSkyError(RuntimeError): pass

class OpenSkyClient:
    def __init__(self, client_id=None, client_secret=None, session=None):
        self.client_id = client_id or os.getenv('OPENSKY_CLIENT_ID')
        self.client_secret = client_secret or os.getenv('OPENSKY_CLIENT_SECRET')
        self.session = session or requests.Session()
        self.token = None
        self.expires = 0

    def _token(self):
        if self.token and time.monotonic() < self.expires:
            return self.token
        if not self.client_id or not self.client_secret:
            raise OpenSkyError('Podaj OpenSky client_id i client_secret (GUI lub zmienne środowiskowe).')
        r = self.session.post(TOKEN_URL, data=dict(grant_type='client_credentials', client_id=self.client_id, client_secret=self.client_secret), timeout=30)
        if r.status_code != 200: raise OpenSkyError(f'Autoryzacja OAuth2: HTTP {r.status_code}')
        data = r.json()
        self.token = data['access_token']
        self.expires = time.monotonic() + max(0, int(data.get('expires_in',1800))-30)
        return self.token

    def flights(self, begin, end):
        """Globalna historia; okno półotwarte UTC [begin,end), maks. 2 h."""
        if begin >= end or end-begin > 7200:
            raise ValueError('Zapytanie musi obejmować najwyżej dwie godziny.')
        for attempt in range(3):
            try:
                r = self.session.get(BASE_URL+'/flights/all', params=dict(begin=begin,end=end-1), headers={'Authorization':'Bearer '+self._token()}, timeout=45)
            except (requests.Timeout, requests.ConnectionError):
                if attempt == 2: raise OpenSkyError('Błąd połączenia z OpenSky; uruchom ponownie, aby wznowić.') from None
                time.sleep(2**attempt); continue
            if r.status_code == 401 and attempt < 2:
                self.token = None; continue
            if r.status_code == 429:
                retry = r.headers.get('X-Rate-Limit-Retry-After-Seconds', r.headers.get('Retry-After','nieznany'))
                raise OpenSkyError(f'Limit API (429). Ponów po odnowieniu limitu ({retry} s lub data). Postęp zapisany w SQLite.')
            if r.status_code == 404: return []
            if r.status_code >= 500 and attempt < 2:
                time.sleep(2**attempt); continue
            if r.status_code != 200: raise OpenSkyError(f'OpenSky /flights/all: HTTP {r.status_code}')
            data = r.json()
            if not isinstance(data,list) or any(not isinstance(x,dict) for x in data):
                raise OpenSkyError('Nieprawidłowa odpowiedź API; okno nie zostanie uznane za kompletne.')
            return data
        raise OpenSkyError('Nie udało się pobrać danych.')
