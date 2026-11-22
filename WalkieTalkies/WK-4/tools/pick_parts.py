import sys, json
sys.path.insert(0, ".")
from lcsc_find import find
def run(label, queries, pkgs=("0603","0402"), n=40, k=4):
    seen=[]
    for q in queries:
        try: res=find(q,n)
        except Exception as e: print(label,"ERR",e); continue
        for p in res:
            if p["package"] in pkgs and p["stock"]>=200 and p["number"] not in [s[0] for s in seen]:
                seen.append((p["number"],p["mpn"],p["package"],p["manufacturer"],p["stock"],p["price"][0][1] if p.get("price") else 0))
    print("##",label)
    for s in seen[:k]: print("  ",s)

for v in ["6.8","15","22","24","27","51","100"]:
    run(v+"nH",[f"{v}nH inductor 0603",f"{v}nH inductor 0402",f"{v}nH inductor"],pkgs=("0603","0402"))
for v in ["2.2","3.9","6.8","7.5","8.2","9.1","10","12","13","18"]:
    run(v+"pF",[f"{v}pF C0G 0603",f"{v}pF C0G 0402",f"{v}pF NP0 50V"],pkgs=("0603","0402"))
