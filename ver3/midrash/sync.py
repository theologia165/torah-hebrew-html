"""Copy only completed readings. Never persist or log temporary image URLs."""
import hashlib, io, json, os, re, sys, time
from pathlib import Path
from urllib.parse import urlsplit
import requests
from PIL import Image, ImageOps

API = "https://midrash-membership.onrender.com/api/"
BASE = Path(__file__).parent
token, expires = "", 0

def check(ok, reason):
    if not ok:
        raise ValueError(reason)

def lab(path, data, headers):
    global token, expires
    if time.monotonic() >= expires:
        r = requests.get(os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"],
            params={"audience":"https://midrashlab.com/actions/sync-torah"},
            headers={"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]},timeout=20)
        check(r.ok, "identity")
        token = r.json()["value"]
        expires = time.monotonic()+150
    r = requests.request("POST" if path.startswith("admin/") else "PUT", API+path,
        headers={**headers,"Authorization":"Bearer "+token},data=data,timeout=330,allow_redirects=False)
    check(r.status_code==200, "Lab HTTP "+str(r.status_code))
    return r.json()

def notion(path, params=None):
    time.sleep(.37)
    for _ in range(4):
        r = requests.get("https://api.notion.com/v1/"+path,params=params,
            headers={"Notion-Version":"2026-03-11","Authorization":"Bearer "+os.environ["NOTION_TOKEN"]},timeout=25)
        if r.status_code!=429:
            check(r.ok,"Notion HTTP "+str(r.status_code))
            return r.json()
        time.sleep(int(r.headers.get("Retry-After","5")))
    raise ValueError("rate limit")

def index():
    pages = {}
    params = {"page_size":100}
    while True:
        result = notion("blocks/"+os.environ["NOTION_PARENT_PAGE_ID"]+"/children",params)
        for block in result["results"]:
            m = re.match(r"^(\d{3})｜",block.get("child_page",{}).get("title","").strip())
            if m:
                check(m[1] not in pages,"duplicate "+m[1])
                pages[m[1]] = block["id"]
        if not result["has_more"]:
            return pages
        params["start_cursor"] = result["next_cursor"]

def jpeg(data):
    with Image.open(io.BytesIO(data)) as im:
        check(im.width*im.height <= 30000000,"dimensions")
        im.load()
        if im.format=="JPEG" and data.endswith(b"\xff\xd9"):
            return data
        out = io.BytesIO()
        ImageOps.exif_transpose(im).convert("RGB").save(out,"JPEG",quality=95)
        return out.getvalue()

def copy(seq, page):
    doc = notion("pages/"+page)
    title = "".join(t["plain_text"] for p in doc["properties"].values() if p["type"]=="title" for t in p["title"])
    check(title.strip().startswith(seq+"｜"),"title mismatch")
    cover = doc.get("cover")
    if not cover:
        print(seq,"NO COVER")
        return False
    url = cover[cover["type"]]["url"]
    check(urlsplit(url).scheme=="https","invalid link")
    with requests.get(url,stream=True,timeout=35) as r:
        check(r.ok,"image HTTP "+str(r.status_code))
        data = r.raw.read(10485761,decode_content=True)
    check(len(data)<=10485760,"image too large")
    data = jpeg(data)
    result = lab("torah/"+seq+"/cover",data,{"Content-Type":"image/jpeg","X-Notion-Page":page.replace("-","")})
    check(result["sequence"]==seq and result["sha256"]==hashlib.sha256(data).hexdigest(),"readback mismatch")
    print(seq,"verified",flush=True)
    return True

def main():
    last = json.loads((BASE.parent/"state/production.json").read_text())["last_completed"]
    seq = last["sequence"]
    check(last["status"]=="PASS" and last["run_id"].startswith(seq+"-"),"not complete")
    for delay in [0,15,45,90,150,90]:
        time.sleep(delay)
        result = lab("admin/torah/import",b'{"run_id":"latest"}',{"Content-Type":"application/json"})
        print("Import",result.get("sequence"),"waiting",result.get("waiting_for"),flush=True)
        if result.get("sequence")==seq or int(result.get("waiting_for") or 0)>int(seq):
            break
    else:
        raise ValueError("production marker not visible yet")
    pages = {seq:last["page_id"]}
    targets = [seq]
    if "--request" in sys.argv:
        targets = json.loads((BASE/"request.json").read_text())["sequences"]
        check(all(re.fullmatch("[0-9]{3}",s) and "001"<=s<=seq for s in targets),"range")
        pages = index()
        targets = list(dict.fromkeys([seq]+targets))
    failed, missing = [], []
    for s in targets:
        for attempt in range(3):
            try:
                if not copy(s,pages[s]):
                    missing.append(s)
                break
            except Exception as exc:
                if attempt==2:
                    print(s,str(exc) if type(exc)==ValueError else type(exc).__name__,flush=True)
                    failed.append(s)
                else:
                    time.sleep(3)
    print("Verified",len(targets)-len(failed)-len(missing),"missing",missing,"failed",failed)
    check(not failed and seq not in missing,"incomplete sync")

if __name__=="__main__":
    try:
        main()
    except Exception as e:
        sys.exit(str(e) if type(e)==ValueError else type(e).__name__)
