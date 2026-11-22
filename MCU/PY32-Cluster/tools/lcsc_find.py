"""Search LCSC via EasyEDA's product search (curl; python urllib gets 403). Usage: lcsc_find.py keyword [n]"""
import json, subprocess, sys, urllib.parse
def find(k, n=8):
    body = urllib.parse.urlencode({"keyword": k, "needAggs": "false", "url": "https://pro.easyeda.com/editor",
                                   "currentPage": 1, "pageSize": n})
    out = subprocess.run(["curl", "-s", "-m", "25", "-X", "POST", "https://pro.easyeda.com/api/eda/product/search",
                          "-d", body], capture_output=True, text=True).stdout
    return json.loads(out)["result"]["productList"]
if __name__ == "__main__":
    for p in find(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8):
        print(p["number"], "|", p["mpn"], "|", p["package"], "|", p["manufacturer"], "| stock", p["stock"], "|",
              p.get("JLCPCB Part Class"), "| $", p["price"][0][1] if p.get("price") else "?")
