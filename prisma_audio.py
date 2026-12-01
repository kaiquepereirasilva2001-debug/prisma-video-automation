"""Optional audio post-processing for Prisma MP4; no paid API."""
import argparse, json, subprocess, sys, tempfile
from pathlib import Path

VOICE="pt_BR-faber-medium"
def run(args):
    subprocess.run([str(a) for a in args],check=True)
def probe(path):
    return json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)]))
def duration(path):
    return float(probe(path)["format"]["duration"])
def has_audio(path):
    return any(s["codec_type"]=="audio" for s in probe(path)["streams"])
def synthesize(text,wav,voice_dir):
    if not text.strip(): raise ValueError("Roteiro vazio")
    model=Path(voice_dir)/(VOICE+".onnx")
    if not model.is_file(): raise FileNotFoundError("Baixe a voz Piper antes de narrar")
    run([sys.executable,"-m","piper","-m",model,"-f",wav,"--",text])
    if not has_audio(wav): raise ValueError("Narração inválida")
def mix(video,output,narration=None,music=None,original=False,voice_gain=1.0,music_gain=.18,original_gain=.35):
    video,output=Path(video),Path(output)
    if video.resolve()==output.resolve(): raise ValueError("Use um arquivo de saída diferente")
    d=duration(video)
    if d<=0: raise ValueError("Vídeo inválido")
    args=["ffmpeg","-hide_banner","-loglevel","error","-y","-i",video]
    tracks=[];idx=1
    if original and has_audio(video): tracks.append((0,original_gain,None))
    if narration:
        nd=duration(narration)
        speed=max(1.,nd/max(.1,d-.15))
        if speed>1.35: raise ValueError("Narração longa demais; encurte o roteiro ou aumente a duração do vídeo")
        args+=["-i",narration];tracks.append((idx,voice_gain,speed));idx+=1
    if music:
        args+=["-stream_loop","-1","-i",music];tracks.append((idx,music_gain,None))
    if any(not 0<=g<=2 for _,g,_ in tracks): raise ValueError("Volume fora do intervalo 0 a 2")
    if not tracks:
        args+=["-map","0:v:0","-c:v","copy","-an"]
    else:
        filters=[]
        for i,(n,g,speed) in enumerate(tracks):
            f=f"[{n}:a:0]aresample=48000,aformat=channel_layouts=stereo"
            if speed and speed>1: f+=f",atempo={speed:.5f}"
            filters.append(f"{f},volume={g},apad,atrim=duration={d:.6f}[a{i}]")
        labels="".join(f"[a{i}]" for i in range(len(tracks)))
        filters.append(labels+f"amix=inputs={len(tracks)}:duration=longest:normalize=0,alimiter=limit=0.95,atrim=duration={d:.6f}[a]")
        args+=["-filter_complex",";".join(filters),"-map","0:v:0","-map","[a]","-c:v","copy","-c:a","aac","-b:a","128k"]
    output.parent.mkdir(parents=True,exist_ok=True)
    run([*args,"-t",str(d),"-movflags","+faststart",output])
    assert abs(duration(output)-d)<.15
    assert has_audio(output)==bool(tracks)
def selftest(directory,voice_dir=None):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp);video=tmp/"base.mp4";music=tmp/"tom.wav";voice=tmp/"voz.wav"
        run(["ffmpeg","-v","error","-y","-f","lavfi","-i","color=c=purple:s=360x640:r=24","-f","lavfi","-i","sine=frequency=330:sample_rate=48000","-t","12","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",video])
        run(["ffmpeg","-v","error","-y","-f","lavfi","-i","sine=frequency=220:sample_rate=48000","-t","2",music])
        mix(video,directory/"teste-sem-audio.mp4")
        mix(video,directory/"teste-audio-original.mp4",original=True)
        mix(video,directory/"teste-trilha-sintetica.mp4",music=music)
        report={"sem_audio":True,"original":True,"trilha":True,"narracao_neural":False,"mix":False}
        if voice_dir:
            synthesize("Olá! Este é um teste de narração em português brasileiro da Prisma.",voice,voice_dir)
            mix(video,directory/"teste-narracao.mp4",narration=voice)
            mix(video,directory/"teste-mix.mp4",narration=voice,music=music,original=True)
            report.update(narracao_neural=True,mix=True)
        (directory/"audio_validacao.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        print("AUDIO OK:",json.dumps(report))
def main():
    a=argparse.ArgumentParser()
    a.add_argument("--video",type=Path);a.add_argument("--output",type=Path)
    a.add_argument("--narrar");a.add_argument("--voice-dir",type=Path)
    a.add_argument("--musica",type=Path);a.add_argument("--original",action="store_true")
    a.add_argument("--volume-voz",type=float,default=1.0);a.add_argument("--volume-musica",type=float,default=.18);a.add_argument("--volume-original",type=float,default=.35)
    a.add_argument("--self-test",type=Path)
    x=a.parse_args()
    if x.self_test: selftest(x.self_test,x.voice_dir);return
    if not x.video or not x.output: a.error("--video e --output são obrigatórios")
    with tempfile.TemporaryDirectory() as tmp:
        voice=None
        if x.narrar is not None:
            if not x.voice_dir: a.error("--voice-dir obrigatório para narração")
            voice=Path(tmp)/"voz.wav";synthesize(x.narrar,voice,x.voice_dir)
        mix(x.video,x.output,voice,x.musica,x.original,x.volume_voz,x.volume_musica,x.volume_original)
if __name__=="__main__": main()
