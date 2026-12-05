"""Run from the studio with .venv/Scripts/python.exe cartoon/produce.py."""
import sys,json,time,hashlib,subprocess,os
from pathlib import Path
from datetime import datetime,timezone
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from studio import ROOT,FF,read,save,validate
import av
import numpy as np

OUT=ROOT/"outputs/monkey_samosa"
CLIPS=OUT/"scene_clips"
AUDIO=OUT/"audio"
for folder in (OUT,CLIPS,AUDIO):folder.mkdir(exist_ok=True)
PROBE=HERE/"node_modules/@ffprobe-installer/win32-x64/ffprobe.exe"
LOG=OUT/"checkpoints.json"
manifest=read(LOG) if LOG.exists() else {}
STORY=[
("Morning rhythm","Chaiwala dances, tilts the kettle and raises a hot cutting chai.",[(.8,"pour"),(1.23,"kettle"),(4.4,"glass")]),
("Just one bite","Plate the samosa, rub palms and lick lips. A curious face peeks up.",[(1.2,"plate"),(1.95,"rub"),(2.58,"lick"),(3.1,"growl"),(4.18,"spark")]),
("The heist","Turn away to serve. Tiptoe out, lift the snack and dart behind the crate.",[(.35,"turn"),(.8,"steps"),(3.11,"pop"),(3.64,"escape")]),
("Caught!","Double take, empty plate, monkey waves and sticks out tongue.",[(.86,"shock"),(1.58,"pop"),(1.92,"dialogue"),(2.94,"raspberry"),(3.9,"chase")]),
("The shortcut","Race past the market, jump the basket, skid on a peel and sit down hard.",[(0,"running"),(1.07,"jump"),(2.25,"hop"),(3.33,"slip"),(3.97,"plop"),(4.23,"stars")]),
("Rooftop snack","Climb the drainpipe. Chaiwala pants and shakes a fist. Bite and chew.",[(.05,"climb"),(1.47,"pant"),(1.91,"landing"),(3.04,"crunch"),(3.45,"chew")]),
("Another one?","Point at a second samosa. The penny drops. Sprint back to the stall.",[(.58,"notice"),(1.69,"shock"),(2.72,"running"),(3.26,"whoosh"),(4,"chatter")]),
("Too late","Five monkeys feast. Look to camera, faint behind the counter. Celebration!",[(0,"feast"),(.81,"stop"),(1.11,"shock"),(2.29,"faint"),(2.98,"plop"),(3.12,"laugh"),(4.33,"sting")])]
timeline={"title":"The Samosa Thief — Chaiwala vs Monkey","fps":30,"size":[1080,1920],"duration":40,"dialogue":"अरे ओ बंदर! मेरा समोसा!","scenes":[]}
for i,(name,desc,events) in enumerate(STORY):
    timeline["scenes"].append(dict(scene=i+1,title=name,action=desc,start=i*5,end=i*5+5,first_frame=i*150,frames=150,cues=[dict(event=k,time=round(i*5+s,3),frame=i*150+round(30*s)) for s,k in events]))
save(OUT/"storyboard.json",timeline)

def probe(p):
    return json.loads(subprocess.check_output([PROBE,"-v","error","-show_entries","stream=codec_name,width,height,duration,avg_frame_rate,nb_frames,sample_rate,channels,start_time:format=duration,size","-of","json",p]))

def render(i,test=False):
    dest=OUT/"stationary_test.mp4" if test else CLIPS/f"scene_{i:02}.mp4"
    n=60 if test else 150
    s=1 if test else 2
    token=hashlib.sha256((HERE/"film.js").read_bytes()+bytes([i,s,n])).hexdigest()
    data=manifest.get(dest.name,{})
    if dest.exists() and token==data.get("digest"):
        try:
            validate(dest,n,[540*s,960*s],False)
            return
        except Exception:pass
    tmp=dest.with_suffix(".working.mp4")
    start=time.perf_counter()
    stamp=datetime.now(timezone.utc).isoformat()
    print("Rendering",dest.name,flush=True)
    with subprocess.Popen(["node",HERE/"film.js",str(i),"-1",str(s),str(n)],stdout=subprocess.PIPE) as prod:
        proc=subprocess.Popen([FF,"-v","error","-y","-f","rawvideo","-pix_fmt","rgba","-s",f"{540*s}x{960*s}","-r","30","-i","pipe:0","-an","-c:v","libx264","-preset","veryfast","-crf","15","-threads","5","-pix_fmt","yuv420p","-movflags","+faststart",str(tmp)],stdin=prod.stdout)
        prod.stdout.close()
        if proc.wait() or prod.wait():raise RuntimeError("Render pipeline failed.")
    validate(tmp,n,[540*s,960*s],False)
    tmp.replace(dest)
    manifest[dest.name]=dict(digest=token,start_utc=stamp,render_seconds=round(time.perf_counter()-start,3),ffprobe=probe(dest))
    save(LOG,manifest)
    print("Saved",dest.name,manifest[dest.name]["render_seconds"],flush=True)

def stationary():
    render(1,True)
    with av.open(str(OUT/"stationary_test.mp4")) as f:
        arr=np.stack([v.to_ndarray(format="gray") for v in f.decode(video=0)]).astype(float)
    results={}
    for k,x,y,w,h in [("fixed_sign",140,35,180,67),("kettle_arm",45,380,168,178),("eyes_brows",182,312,151,92),("glass_arm",322,495,79,135)]:
        results[k]=round(float(arr[:,y:y+h,x:x+w].std(axis=0).mean()),2)
    assert results["fixed_sign"]<2 and min(list(results.values())[1:])>3,results
    print(results)
    save(OUT/"stationary_test.json",results)

def assemble():
    dest=OUT/"final_video.mp4"
    tmp=OUT/"master.working.mp4"
    listing=CLIPS/"concat.txt"
    listing.write_text("".join(f"file 'scene_{i:02}.mp4'\n" for i in range(1,9)),encoding="ascii")
    start=time.perf_counter()
    subprocess.run([FF,"-y","-v","error","-f","concat","-safe","1","-i",listing,"-i",AUDIO/"mix.wav","-map","0:v","-map","1:a","-c:v","copy","-c:a","aac","-b:a","224k","-movflags","+faststart","-metadata","title="+timeline["title"],tmp],check=True)
    validate(tmp,1200,[1080,1920])
    info=probe(tmp)
    streams=info["streams"]
    delta=abs(float(streams[1]["duration"])-float(streams[0]["duration"]))
    assert delta<.034 and float(info["format"]["duration"])<=40.04
    qa=[]
    prev=None
    with av.open(str(tmp)) as c:
        for j,f in enumerate(c.decode(video=0)):
            if j%150==0:
                qa.append({"scene":j//150+1,"frames":0,"blank_frames":0,"identical_neighbors":0,"max_pts_error_ms":0})
                prev=None
            a=qa[-1]
            a["frames"]+=1
            x=f.reformat(width=180,height=320,format="gray").to_ndarray()
            if x.std()<4:a["blank_frames"]+=1
            if prev is not None and np.array_equal(x,prev):a["identical_neighbors"]+=1
            a["max_pts_error_ms"]=max(a["max_pts_error_ms"],round(abs(f.time-j/30)*1000,4))
            prev=x
    assert len(qa)==8 and all(x["frames"]==150 and not x["blank_frames"] and not x["identical_neighbors"] for x in qa)
    subprocess.run([FF,"-v","error","-xerror","-i",tmp,"-f","null","-"],check=True)
    tmp.replace(dest)
    master=round(time.perf_counter()-start,3)
    scenes=round(sum(m["render_seconds"] for k,m in manifest.items() if k.startswith("scene_")),3)
    report=dict(title=timeline["title"],engine="Original articulated 2D Canvas rigs • Skia CPU + FFmpeg libx264",cloud_cost_usd=0,video_render_seconds=scenes,stationary_test_seconds=manifest["stationary_test.mp4"]["render_seconds"],assembly_and_validation_seconds=master,stationary_test=read(OUT/"stationary_test.json"),ffprobe=info,av_duration_difference_s=delta,scenes=qa,checkpoints=manifest,audio=read(AUDIO/"cues.json"),limitations=["Synthesized Hindi speech and stylized cartoon vocalizations","Keyframed mouth movement, not phoneme capture"])
    save(OUT/"render_report.json",report)
    print(dest,info,scenes)
if __name__=="__main__":
    stationary()
    if "--test" not in sys.argv:
        for i in range(1,9):render(i)
        if "--clips" not in sys.argv: assemble()
