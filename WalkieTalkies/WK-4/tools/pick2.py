import sys
sys.path.insert(0,".")
from lcsc_find import find
from concurrent.futures import ThreadPoolExecutor
Q={"27pF C0G 0603":("0603",),"100pF C0G 0603":("0603",),"2200pF 50V X7R 0603":("0603",),"10nF 50V X7R 0603":("0603",),
"2.2k resistor 0603 1%":("0603",),"2.7k resistor 0603 1%":("0603",),"51 ohm resistor 0603 1%":("0603",),"100k resistor 0603 1%":("0603",),
"47uF 10V 1206 X5R ceramic":("1206","0805"),"AP2112K-3.3TRG1":("SOT-23-5",),"SMA edge mount female 50 ohm":None,"2P 2.54mm pin header":None,
"XIN 30MHz 10pF 3225":None,"WS2812B-2020 LED":None}
def go(k):
    try: return k,find(k,25)
    except Exception as e: return k,[]
with ThreadPoolExecutor(6) as ex:
    for k,res in ex.map(go,Q):
        pk=Q[k]; out=[]
        for p in res:
            if (pk is None or p["package"] in pk) and p["stock"]>=300: out.append((p["number"],p["mpn"],p["package"],p["manufacturer"],p["stock"],p["price"][0][1] if p.get("price") else 0))
        print("##",k)
        for o in out[:3]: print("  ",o)
