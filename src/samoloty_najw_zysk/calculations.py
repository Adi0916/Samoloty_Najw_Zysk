import math
from decimal import Decimal, ROUND_HALF_UP

def cents(x): return int((Decimal(str(x))*100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
def haversine(a,b):
    p,q=math.radians(a.latitude),math.radians(b.latitude)
    u=math.sin((q-p)/2)**2+math.cos(p)*math.cos(q)*math.sin(math.radians(b.longitude-a.longitude)/2)**2
    return 6371*2*math.asin(math.sqrt(min(1,max(0,u))))
def airport_fee(a): return 2250 if a.type=='large_airport' else 1400

def operating_cost(a,b,d,t,p):
    return airport_fee(a)+airport_fee(b)+p.operating_hourly_pln*t+p.operating_km_pln*d

def multiplier(s):
    h=(s%96)//4; dow=(s//96)%7+1
    tod=1.35 if 6<=h<=9 or 16<=h<=20 else 1.05 if 10<=h<=15 else .70 if 21<=h<=23 else .25
    return tod*(1.15 if dow in (1,5,7) else .95)
