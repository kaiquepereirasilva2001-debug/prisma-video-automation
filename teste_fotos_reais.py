"""Development-only regression test with licensed photos; not a commercial deliverable."""
import json
from pathlib import Path
from PIL import Image
from prisma_cloud import catalog,fetch,SHOP,load_photo,render
import subprocess, tempfile

SOURCES=[
 {"origem":"https://upload.wikimedia.org/wikipedia/commons/c/cb/Xbox_Series_Controller_Carbon_Black.jpg","autor":"uKER","pagina":"https://commons.wikimedia.org/wiki/File:Xbox_Series_Controller_Carbon_Black.jpg"},
 {"origem":"https://upload.wikimedia.org/wikipedia/commons/7/7c/Xbox_Wireless_Controller_Carbon_Black.jpg","autor":"Der. Bellemer","pagina":"https://commons.wikimedia.org/wiki/File:Xbox_Wireless_Controller_Carbon_Black.jpg"}
]
p=catalog(fetch(SHOP).decode("utf-8-sig"))["1f21dc6d869d"]
assert "Xbox" in p["nome"] and "Carbon Black" in p["nome"]
p={**p,"roteiro":{"cenas":[{"titulo":"TESTE COM FOTO REAL","texto":"Controle Xbox Carbon Black."},{"titulo":"DETALHES DO MODELO","texto":"Botões, direcionais e acabamento preto."},{"titulo":"AMOSTRA DE DESENVOLVIMENTO","texto":"Teste técnico de integração, não publicado."}]}}
out=Path("resultado_fotos");out.mkdir(exist_ok=True)
imgs=[load_photo(s) for s in SOURCES]
license_url="https://creativecommons.org/licenses/by-sa/4.0/"
with tempfile.TemporaryDirectory() as t:
    base=Path(t)/"base.mp4"
    report=render(p,imgs,base)
    credits="Fotos: uKER e Der. Bellemer / Wikimedia Commons | CC BY-SA 4.0 | recorte e zoom"
    overlay="drawbox=x=0:y=1848:w=iw:h=72:color=black@0.85:t=fill,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:textfile=creditos_overlay.txt:fontsize=22:fontcolor=white:x=(w-tw)/2:y=1867"
    Path("creditos_overlay.txt").write_text(credits,encoding="utf-8")
    subprocess.run(["ffmpeg","-y","-v","error","-i",str(base),"-vf",overlay,"-c:v","libx264","-preset","fast","-crf","23","-movflags","+faststart","-an",str(out/"teste-xbox.mp4")],check=True)
    Path("creditos_overlay.txt").unlink()
(out/"CREDITOS.txt").write_text("Teste de desenvolvimento, não publicado.\nVídeo adaptado sob CC BY-SA 4.0: "+license_url+"\nAlterações: redimensionamento, composição, zoom e textos. Sem endosso dos autores.\n"+"\n".join(s["autor"]+" — "+s["pagina"] for s in SOURCES),encoding="utf-8")
(out/"relatorio.json").write_text(json.dumps({"produto":p["nome"],"link_prisma":p["link_prisma"],"fotos":len(imgs),"licenca":license_url,**report},ensure_ascii=False,indent=2),encoding="utf-8")
print("FOTOS REAIS OK",p["nome"],len(imgs))
