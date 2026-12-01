"""Upload a reviewed local MP4 using Supabase Storage's authenticated API.
Run in an authorized production environment, not a GitHub Actions runner.
The secret is injected in the process environment, never stored in this repository.
"""
import argparse, hashlib, json, os, re, subprocess
from pathlib import Path
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler
from publicar_links import STORAGE_HOST, STORAGE_PREFIX, MAX, verify

BASE="https://"+STORAGE_HOST
BUCKET="prisma-videos"
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("Unexpected storage redirect")

def upload(path,slug):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}",slug): raise ValueError("Invalid slug")
    if not path.is_file() or path.stat().st_size>MAX: raise ValueError("File absent or above 20 MiB")
    data=path.read_bytes()
    if len(data)<12 or data[4:8]!=b"ftyp": raise ValueError("Not an MP4")
    meta=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)]))
    v=next((s for s in meta["streams"] if s["codec_type"]=="video"),{})
    if (v.get("width"),v.get("height"),v.get("codec_name"))!=(1080,1920,"h264") or not 4<=float(meta["format"]["duration"])<=900:
        raise ValueError("Expected vertical H.264 MP4 with duration 4–900 seconds")
    key=os.environ.get("PRISMA_SUPABASE_STORAGE_KEY")
    if not key: raise RuntimeError("Configure an authorized server-side Storage credential")
    sha=hashlib.sha256(data).hexdigest()
    object_path="publicados/"+slug+"-"+sha[:12]+".mp4"
    url=BASE+"/storage/v1/object/"+BUCKET+"/"+object_path
    headers={"apikey":key,"Content-Type":"video/mp4","x-upsert":"false"}
    # Legacy JWT credentials use Bearer; new secret keys use apikey.
    if key.startswith("eyJ"): headers["Authorization"]="Bearer "+key
    with build_opener(NoRedirect()).open(Request(url,data=data,headers=headers,method="POST"),timeout=60) as response:
        if response.status not in (200,201): raise RuntimeError("Storage upload failed")
    public_url=BASE+STORAGE_PREFIX+object_path
    verify(public_url,sha)
    return {"media_url":public_url,"sha256":sha,"bytes":len(data),"duration":float(meta["format"]["duration"]),"revisado":True}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("file",type=Path);p.add_argument("--slug",required=True)
    p.add_argument("--revisado",action="store_true",help="Confirm rights, accuracy and final video review")
    a=p.parse_args()
    if not a.revisado:p.error("Explicit final review required")
    print(json.dumps(upload(a.file,a.slug),ensure_ascii=False,indent=2))
if __name__=="__main__": main()
