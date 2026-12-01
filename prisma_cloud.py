"""Prisma cloud catalog/video integration. No paid services or automatic posting."""
import argparse, json, re, subprocess, tempfile, io
from pathlib import Path
from urllib.parse import urljoin, urlparse, quote
from urllib.request import Request, urlopen
from collections import Counter
from bs4 import BeautifulSoup
from PIL import Image, ImageDraw, ImageFont, ImageOps

SHOP="https://prismapop.com.br/loja.html"
ROOT=Path(__file__).resolve().parent
OUT=ROOT/"resultado"
Image.MAX_IMAGE_PIXELS=25_000_000

def fetch(url, limit=12_000_000):
    if urlparse(url).scheme!="https": raise ValueError("HTTPS required")
    with urlopen(Request(url,headers={"User-Agent":"PrismaVideoPins/2.0"}),timeout=25) as r:
        if urlparse(r.geturl()).scheme!="https": raise ValueError("Insecure redirect")
        data=r.read(limit+1)
    if len(data)>limit: raise ValueError("Resource too large")
    return data

def text(card,sel):
    n=card.select_one(sel)
    return " ".join(n.stripped_strings) if n else ""

def catalog(html):
    result={}
    for c in BeautifulSoup(html,"html.parser").select("article.product-card[data-shop-product]"):
        anchor=c.get("id","")
        a=c.select_one("a.buy-button[href]")
        img=c.select_one("img.shop-catalog-photo[src]")
        name=text(c,"h2")
        if not (re.fullmatch(r"produto-[a-zA-Z0-9_-]+",anchor) and a and name): continue
        pid=anchor.removeprefix("produto-")
        affiliate=urljoin(SHOP,a["href"])
        if urlparse(affiliate).scheme!="https": continue
        result[pid]={"id":pid,"nome":name,"descricao":text(c,".shop-description"),
            "categoria":text(c,".product-category"),"imagem_candidata":urljoin(SHOP,img["src"]) if img else "",
            "link_prisma":SHOP+"?produto="+quote(pid)+"#"+anchor,"link_afiliado":affiliate}
    if not result: raise RuntimeError("Nenhum produto encontrado; verifique o HTML publicado.")
    return result

def load_scripts(products):
    path=ROOT/"roteiros_ia.json"
    raw=json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    valid={}; rejected={}
    def normalize(t):
        return " ".join(re.findall(r"\w+",t.casefold()))
    for pid,script in raw.items():
        p=products.get(pid)
        if not p or script.get("nome")!=p["nome"] or normalize(script.get("fato_catalogo",""))!=normalize(p["descricao"]):
            rejected[pid]="Produto ou descrição mudou: revisar roteiro"; continue
        scenes=script.get("cenas",[])
        if len(scenes)!=3 or [(x.get("inicio"),x.get("fim")) for x in scenes]!=[(0,4),(4,8),(8,12)] or any(not x.get("titulo") or not x.get("texto") for x in scenes):
            rejected[pid]="Estrutura de cenas inválida";continue
        valid[pid]=script
    return valid,rejected

def load_approvals():
    p=ROOT/"autorizacoes.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

def photos(p, approvals):
    return [a for a in approvals.get(p["id"],[]) if isinstance(a,dict)
        and a.get("autorizacao","").strip() and a.get("origem","")
        and urlparse(a["origem"]).scheme=="https"][:3]

def load_photo(a):
    with Image.open(io.BytesIO(fetch(a["origem"]))) as im:
        im=ImageOps.exif_transpose(im).convert("RGBA")
        im.thumbnail((1600,1600))
        return im.copy()

def font(n,bold=False):
    return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",n)

def block(d,s,x,y,w,n=55,maxlines=3,bold=True,color="white"):
    for size in range(n,23,-2):
        f=font(size,bold); lines=[]; line=""
        for word in s.split():
            nxt=(line+" "+word).strip()
            if line and d.textlength(nxt,font=f)>w: lines.append(line);line=word
            else: line=nxt
        if line: lines.append(line)
        if len(lines)<=maxlines and all(d.textlength(l,font=f)<=w for l in lines): break
    lines=lines[:maxlines]
    for l in lines:
        while len(l)>1 and d.textlength(l,font=f)>w: l=l[:-2]+"…"
        d.text((x,y),l,font=f,fill=color); y+=int(size*1.2)

def frame(p,photo,scene,index,total,demo=False):
    im=Image.new("RGB",(1080,1920),"#161024");d=ImageDraw.Draw(im)
    for y in range(1920):
        t=y/1919; d.line((0,y,1080,y),fill=(int(20+31*t),int(15+9*t),int(37+43*t)))
    d.text((74,75),"PRISMA / LOJA",font=font(44,True),fill="white")
    if demo: d.text((74,140),"TESTE TÉCNICO — IMAGEM FICTÍCIA",font=font(27,True),fill="#f0be82")
    script=p.get("roteiro",{}).get("cenas",[])
    chosen=script[scene] if len(script)==3 else {}
    block(d,chosen.get("titulo",["CONHEÇA O PRODUTO","DETALHES","CONFIRA NA PRISMA"][scene]),74,225,930,32,1,color="#D2B6FF")
    block(d,p["nome"],74,285,930,68,3)
    d.rounded_rectangle((72,560,1008,1370),radius=38,fill="#FAFAFC")
    photo=ImageOps.contain(photo,(880,735) if scene==1 else (840,690),Image.Resampling.LANCZOS)
    im.paste(photo,((1080-photo.width)//2,965-photo.height//2),photo)
    label=f"Foto {index+1} de {total}" if total>1 else ("Aproximação da mesma foto" if scene==1 else "Imagem do produto")
    d.text((74,1400),label,font=font(28),fill="#D2B6FF")
    if scene==2:
        d.rounded_rectangle((72,1480,1008,1600),radius=32,fill="#D0B6FF")
        d.text((540,1540),"VER NA LOJA PRISMA",font=font(43,True),fill="#201331",anchor="mm")
        block(d,chosen.get("texto","Confira preço e disponibilidade no site."),74,1630,930,34,2,False)
    else:
        block(d,chosen.get("texto",p["descricao"] or p["categoria"]),74,1490,930,44,3,False)
    d.text((74,1770),"prismapop.com.br",font=font(34,True),fill="white")
    d.text((74,1820),"Publicidade • link de afiliado",font=font(24),fill="#D2B6FF")
    return im

def render(p,images,output,demo=False):
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        inputs=[];filters=[]
        for s in range(3):
            i=min(s,len(images)-1)
            file=Path(tmp)/f"{s}.png"
            frame(p,images[i],s,i,len(images),demo).save(file)
            inputs += ["-i",str(file)]
            filters.append(f"[{s}:v]scale=1620:2880,zoompan=z='1+0.025*on/95':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=96:s=1080x1920:fps=24,setsar=1,format=yuv420p[v{s}]")
        filters.append("[v0][v1][v2]concat=n=3:v=1:a=0[v]")
        subprocess.run(["ffmpeg","-y","-loglevel","error","-filter_complex_threads","2",*inputs,
            "-filter_complex",";".join(filters),"-map","[v]","-c:v","libx264","-threads","2","-preset","fast","-crf","22","-movflags","+faststart","-an",str(output)],check=True)
    frame(p,images[0],0,0,len(images),demo).save(output.with_suffix(".jpg"),quality=90)
    meta=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(output)]))
    v=next(s for s in meta["streams"] if s["codec_type"]=="video")
    assert (v["width"],v["height"],v["codec_name"])==(1080,1920,"h264")
    assert abs(float(meta["format"]["duration"])-12)<0.1
    return {"width":v["width"],"height":v["height"],"duration":float(meta["format"]["duration"]),"bytes":output.stat().st_size}

def render_with_audio(p,images,output,args,demo=False):
    """Audio is opt-in. A failed narration never becomes a silent commercial export."""
    if not args.narrar and not args.musica:
        return {**render(p,images,output,demo),"narracao":False,"trilha":False}
    from prisma_audio import synthesize,mix,has_audio
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        base=tmp/"base.mp4"
        stats=render(p,images,base,demo)
        voice=None
        if args.narrar:
            narration=p.get("roteiro",{}).get("narracao","")
            if not narration.strip():
                raise ValueError("Roteiro com narração obrigatória para o modo narrado")
            voice=tmp/"voz.wav"
            synthesize(narration,voice,args.voice_dir)
        mixed=tmp/"final.mp4"
        mix(base,mixed,narration=voice,music=args.musica,voice_gain=args.volume_voz,music_gain=args.volume_musica)
        assert has_audio(mixed)
        output.parent.mkdir(parents=True,exist_ok=True)
        import shutil
        shutil.copyfile(mixed,output)
        shutil.copyfile(base.with_suffix(".jpg"),output.with_suffix(".jpg"))
        return {**stats,"bytes":output.stat().st_size,"narracao":bool(voice),"trilha":bool(args.musica)}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--render-approved",action="store_true")
    parser.add_argument("--narrar",action="store_true",help="Ativar voz Faber; sem esta opção, não há narração.")
    parser.add_argument("--voice-dir",type=Path)
    parser.add_argument("--musica",type=Path,help="Trilha local autorizada.")
    parser.add_argument("--volume-voz",type=float,default=1.0)
    parser.add_argument("--volume-musica",type=float,default=.18)
    args=parser.parse_args()
    if args.narrar and not args.voice_dir: parser.error("--voice-dir obrigatório com --narrar")
    if args.musica and not args.musica.is_file(): parser.error("Arquivo de música inexistente")
    products=catalog(fetch(SHOP).decode("utf-8-sig"))
    scripts,rejected=load_scripts(products)
    for pid,script in scripts.items():
        products[pid]["roteiro"]=script
    approvals=load_approvals()
    eligible=[p for p in products.values() if photos(p,approvals)]
    renderable=[p for p in eligible if not args.narrar or p.get("roteiro",{}).get("narracao","").strip()]
    OUT.mkdir(exist_ok=True)
    report={"catalogo_total":len(products),"com_imagem_candidata":sum(bool(p["imagem_candidata"]) for p in products.values()),
        "links_afiliado_preservados":sum(bool(p["link_afiliado"]) for p in products.values()),
        "categorias":dict(Counter(p["categoria"] for p in products.values())),
        "aptos_com_autorizacao":len(eligible),"aguardando_autorizacao":len(products)-len(eligible),
        "amostra":[{"id":p["id"],"nome":p["nome"],"link_prisma":p["link_prisma"]} for p in list(products.values())[:5]],
        "videos_comerciais_gerados":[],"roteiros_compativeis":len(scripts),"roteiros_revisar":rejected}
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if args.render_approved:
        for p in renderable[:2]:
            imgs=[load_photo(a) for a in photos(p,approvals)]
            stats=render_with_audio(p,imgs,OUT/f'{p["id"]}.mp4',args)
            report["videos_comerciais_gerados"].append({"id":p["id"],"link":p["link_prisma"],**stats})
    else:
        demo={"nome":"Teste do motor de vídeo","descricao":"Amostra sintética. Não representa produto comercial.","categoria":"Teste"}
        demo["roteiro"]={"narracao":"Olá! Este é um teste de narração da Prisma. Estamos validando a integração entre roteiro, áudio e vídeo.","cenas":[{"titulo":"TESTE DE ROTEIRO","texto":"Primeira cena de demonstração."},{"titulo":"SEGUNDA CENA","texto":"Texto específico para cada cena."},{"titulo":"FIM DO TESTE","texto":"Amostra técnica sem anúncio."}]}
        imgs=[]
        for c in ("#6955a7","#4e768e"):
            im=Image.new("RGBA",(850,650),"#ededed");d=ImageDraw.Draw(im)
            d.rounded_rectangle((150,120,700,530),radius=70,fill=c);d.text((35,40),"TESTE",font=font(36),fill="#202020");imgs.append(im)
        report["validacao_tecnica"]=render_with_audio(demo,imgs,OUT/"teste-sintetico.mp4",args,True)
    (OUT/"relatorio.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    (OUT/"roteiros_validados.json").write_text(json.dumps(scripts,ensure_ascii=False,indent=2),encoding="utf-8")
    print("OK:",json.dumps(report,ensure_ascii=False))
if __name__=="__main__": main()
