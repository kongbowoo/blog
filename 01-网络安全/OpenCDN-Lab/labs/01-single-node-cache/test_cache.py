#!/usr/bin/env python3
"""Check that two fresh requests for one URL produce one origin GET."""
from pathlib import Path
from urllib.request import Request, urlopen
import time

HERE = Path(__file__).resolve().parent
LOG = HERE / "origin-access.log"
URL = "http://127.0.0.1:8080/asset.txt"
HEADERS = {"Host": "cdn.lab"}

def get():
    req = Request(URL, headers=HEADERS)
    with urlopen(req, timeout=5) as response:
        return response.status, response.headers, response.read()

LOG.write_text("", encoding="utf-8")
try:
    first = get()
    second = get()
except Exception as exc:
    raise SystemExit(f"Request failed: {exc}. Check origin and ATS status/config first.")

time.sleep(0.2)
lines = [line for line in LOG.read_text(encoding="utf-8").splitlines()
         if " GET " in line]
print(f"First status : {first[0]}")
print(f"Second status: {second[0]}")
print(f"Body equal   : {first[2] == second[2]}")
print(f"Origin GETs  : {len(lines)}")
for line in lines:
    print("ORIGIN:", line)
if first[0] != 200 or second[0] != 200 or first[2] != second[2]:
    raise SystemExit("FAIL: unexpected response")
if len(lines) != 1:
    raise SystemExit("FAIL: expected exactly one origin GET for two fresh identical requests")
print("PASS: second request was served without another origin GET")
