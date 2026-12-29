"""Copy only completed readings. Never persist or log temporary image URLs."""
import hashlib, io, json, os, re, sys, time
from pathlib import Path
from urllib.parse import urlsplit
import requests
from PIL import Image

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

def read_cover(seq, run):
    import boto3, subprocess
    from botocore.config import Config
    check(bool(re.fullmatch(r"[0-9]{3}-[a-z0-9][a-z0-9-]{0,79}",run)) and run[:3]==seq, "run mismatch")
    # The sparse checkout excludes media. Read only the committed QA receipt.
    receipt = json.loads(subprocess.check_output(
        ["git","show",f"HEAD:ver3/runs/{run}/cover-ready.json"]))
    key = f"covers/{run}/cover.jpg"
    check(receipt.get("status")=="PASS" and receipt.get("object_key")==key
          and receipt.get("run_id")==run, "unverified cover")
    endpoint = urlsplit(os.environ["R2_ENDPOINT"])
    check(endpoint.scheme=="https" and (endpoint.hostname or "").endswith(".r2.cloudflarestorage.com"), "invalid R2 endpoint")
    client=boto3.client("s3", endpoint_url="https://"+endpoint.netloc,
          aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
          aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
          region_name="auto", config=Config(signature_version="s3v4",retries={"max_attempts":1}))
    data=client.get_object(Bucket=os.environ["R2_BUCKET"],Key=key)["Body"].read(10485761)
    check(len(data)<=10485760 and hashlib.sha256(data).hexdigest()==receipt["sha256"], "cover integrity")
    with Image.open(io.BytesIO(data)) as im:
        check(im.size==(1200,630) and im.format=="JPEG","cover dimensions")
        im.verify()
    return data

def copy(seq, run):
    data = read_cover(seq,run)
    result = lab("torah/"+seq+"/cover",data,{"Content-Type":"image/jpeg","X-Torah-Run":run})
    check(result["sequence"]==seq and result["sha256"]==hashlib.sha256(data).hexdigest(),"readback mismatch")
    print(seq,"R2 cover verified",flush=True)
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
    runs = {seq:last["run_id"]}
    targets = [seq]
    if "--request" in sys.argv:
        targets = json.loads((BASE/"request.json").read_text())["sequences"]
        check(all(re.fullmatch("[0-9]{3}",s) and "001"<=s<=seq for s in targets),"range")
        # Old requests may name several readings. Never guess among duplicate RUNs.
        import subprocess
        paths = subprocess.check_output(["git","ls-tree","-d","--name-only","HEAD:ver3/runs"],text=True).splitlines()
        for s in targets:
            if s!=seq:
                candidates=[p for p in paths if p.startswith(s+"-")]
                check(len(candidates)==1,"ambiguous historical run: "+s)
                runs[s]=candidates[0]
        targets = list(dict.fromkeys([seq]+targets))
    failed, missing = [], []
    for s in targets:
        for attempt in range(3):
            try:
                if not copy(s,runs[s]):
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
