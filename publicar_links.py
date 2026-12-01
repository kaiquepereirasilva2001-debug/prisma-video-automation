"""Export verified public MP4 URLs to Pinterest. Does not upload or publish."""
import argparse, csv, hashlib, json, re, tempfile
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

FIELDS=["Title","Media URL","Pinterest board","Thumbnail","Description","Link","Publish date","Keywords"]
HOST="prismapop.com.br"
PREFIX="/assets/videos/prisma/"
STORAGE_HOST="zsevdmdstuapphfsnlan.supabase.co"
STORAGE_PREFIX="/storage/v1/object/public/prisma-videos/"
MAX=20*1024*1024

def allowed(url):
    u=urlsplit(url)
    return (u.scheme=="https" and not u.query and not u.fragment and (
        (u.netloc==HOST and re.fullmatch(PREFIX+r"[a-zA-Z0-9_-]+\.mp4",u.path) is not None) or
        (u.netloc==STORAGE_HOST and re.fullmatch(STORAGE_PREFIX+r"publicados/[a-zA-Z0-9_-]+\.mp4",u.path) is not None)))

class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not allowed(newurl): raise ValueError("Redirecionamento fora da pasta de mídia")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def verify(url,expected):
    if not allowed(url): raise ValueError("URL de mídia inválida")
    if not re.fullmatch(r"[0-9a-f]{64}",expected): raise ValueError("SHA256 inválido")
    opener=build_opener(SafeRedirect())
    with opener.open(Request(url,headers={"User-Agent":"PrismaVideoValidator/1.0"}),timeout=20) as r:
        if r.status!=200 or not allowed(r.geturl()) or r.headers.get_content_type()!="video/mp4":
            raise ValueError("O servidor não entregou MP4 público")
        data=r.read(MAX+1)
    if len(data)>MAX or len(data)<12 or data[4:8]!=b"ftyp":
        raise ValueError("Arquivo inválido ou acima do limite de 20 MiB")
    if hashlib.sha256(data).hexdigest()!=expected: raise ValueError("Arquivo não corresponde ao vídeo aprovado")

def rows(products,manifest,approvals,verify_media=verify):
    result=[]; errors=[]; used=set()
    for pid,item in manifest.items():
        try:
            p=products[pid]
            if not approvals.get(pid) or item.get("revisado") is not True:
                raise ValueError("Fotografias autorizadas e revisão do vídeo obrigatórias")
            url=item["media_url"]
            if not allowed(url): raise ValueError("URL de mídia inválida")
            if url in used: raise ValueError("URL duplicada")
            verify_media(url,item["sha256"])
            used.add(url)
            disclosure="Publicidade: a Prisma pode receber comissão por compras pelos links de afiliado."
            desc=(p["descricao"][:350]+" "+disclosure).strip()[:500]
            result.append(dict(zip(FIELDS,[p["nome"][:100],url,"Loja Prisma","00:01",desc,p["link_prisma"],"",p["categoria"]])))
        except (KeyError,ValueError,TypeError, OSError) as exc:
            errors.append({"id":pid,"motivo":str(exc)})
    return result,errors

def write_csv(path,data):
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(data)

def selftest():
    p={"x":{"nome":"Produto teste","descricao":"Descrição","categoria":"Teste","link_prisma":"https://prismapop.com.br/loja.html?produto=x#produto-x"}}
    url="https://prismapop.com.br/assets/videos/prisma/teste.mp4"
    item={"media_url":url,"sha256":"a"*64,"revisado":True}
    check=lambda u,h: None
    assert rows(p,{"x":item},{},check)[0]==[]
    assert rows(p,{"x":dict(item,media_url="https://example.com/teste.mp4")},{"x":[{}]},check)[0]==[]
    storage_url="https://"+STORAGE_HOST+STORAGE_PREFIX+"publicados/teste.mp4"
    assert allowed(storage_url)
    assert not allowed(storage_url+"?token=abc")
    assert not allowed("https://"+STORAGE_HOST+STORAGE_PREFIX+"testes/prisma-storage-fixture.mp4")
    assert not allowed(storage_url.replace("prisma-videos","dixi-assets"))
    assert rows(p,{"x":dict(item,media_url=storage_url)},{"x":[{}]},check)[0][0]["Media URL"]==storage_url
    data,errors=rows(p,{"x":item},{"x":[{}]},check)
    assert len(data)==1 and not errors and data[0]["Link"]==p["x"]["link_prisma"]
    def reject(u,h): raise ValueError("hash divergente")
    assert rows(p,{"x":item},{"x":[{}]},reject)[0]==[]
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/"pins.csv";write_csv(file,data)
        with file.open(encoding="utf-8",newline="") as f: assert list(csv.DictReader(f))==data
    print("OK: revisao obrigatoria, URL externa bloqueada, integridade obrigatoria, link do produto e CSV verificados (simulados).")

def main():
    a=argparse.ArgumentParser()
    a.add_argument("--self-test",action="store_true")
    a.add_argument("--manifest",type=Path,default=Path("videos_publicados.json"))
    a.add_argument("--output",type=Path,default=Path("resultado"))
    args=a.parse_args()
    if args.self_test: selftest();return
    from prisma_cloud import catalog,fetch,SHOP,load_approvals,photos
    products=catalog(fetch(SHOP).decode("utf-8-sig"))
    approvals={pid:photos(p,load_approvals()) for pid,p in products.items()}
    manifest=json.loads(args.manifest.read_text(encoding="utf-8"))
    data,errors=rows(products,manifest,approvals)
    args.output.mkdir(parents=True,exist_ok=True)
    write_csv(args.output/"pinterest.csv",data)
    (args.output/"links_status.json").write_text(json.dumps({"prontos":len(data),"bloqueados":errors},ensure_ascii=False,indent=2),encoding="utf-8")
    print("Links verificados:",len(data),"bloqueados:",len(errors))

if __name__=="__main__": main()
