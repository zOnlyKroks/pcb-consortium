import sys
sys.path.insert(0,".")
from lcsc_find import find
from concurrent.futures import ThreadPoolExecutor
Q=["SMA-KE edge mount SMA female","SMA-KWE end launch","1x2P 2.54mm straight pin header","9.1pF 0603 NP0 50V","JST PH 2P 2.0mm SMD speaker connector","X322530MMB4SI","Speaker 8 ohm 1W 28mm"]
def go(k):
    try: return k,find(k,10)
    except Exception: return k,[]
with ThreadPoolExecutor(6) as ex:
    for k,res in ex.map(go,Q):
        print("##",k)
        for p in res[:5]:
            if p["stock"]>=50: print("  ",p["number"],p["mpn"],p["package"],p["manufacturer"],p["stock"],p["price"][0][1] if p.get("price") else 0)
