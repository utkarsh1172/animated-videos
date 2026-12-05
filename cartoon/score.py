"""Original sample-scheduled score, sound design and dialogue. No stock music."""
import time
start=time.perf_counter()
from pathlib import Path
import wave,json
import numpy as np
from subprocess import run
import sys
root=Path(__file__).resolve().parent
out=root.parent/"outputs/monkey_samosa/audio"
if not (out/"hindi.wav").exists():run([sys.executable,root/"voice.py"],check=True)
R=48000
N=R*40
rng=np.random.default_rng(1156)
T=np.arange(N)/R
music,fx,vox=[np.zeros((N,2)) for _ in range(3)]
tau=np.pi*2
sin,exp,pi=np.sin,np.exp,np.pi
def write(name,a):
    with wave.open(str(out/(name+".wav")),"wb") as w:
        w.setparams((2,2,R,0,"NONE",""))
        w.writeframes((np.clip(a,-.999,.999)*32767).astype('<i2').tobytes())
def add(buf,at,x,g=1,pan=0):
    i=round(at*R);n=min(len(x),N-i)
    if n<1:return
    a=x[:n]*g
    buf[i:i+n,0]+=a*np.sqrt(1-pan)
    buf[i:i+n,1]+=a*np.sqrt(1+pan)
def axis(d):
    return np.arange(round(d*R))/R
def env(t,attack=.005,release=.04):
    return np.minimum(1,t/attack)*np.minimum(1,(len(t)/R-t)/release)
def hz(n):return 440*2**((n-69)/12)
def noise(t,k=1):
    a=rng.normal(0,1,len(t))
    if k==1:return a
    return np.convolve(a,np.ones(k)/np.sqrt(k),'same')
def note(at,n,d,g=.1,kind="pluck",pan=0):
    t=axis(d)
    f=hz(n)
    p=tau*f*t
    if kind=="pluck":
        z=(sin(p)+.44*sin(2.006*p)*exp(-11*t)+.27*sin(p*3.012)*exp(-8*t)+.13*sin(p*5.017)*exp(-21*t)+.08*noise(t,4)*exp(-75*t))*exp(-6*t/d)
    if kind=="bass":
        z=(sin(p+.12*sin(9*t))+.34*sin(2*p)+.21*sin(3*p))*exp(-3*t/d)
    if kind=="reed":
        p+=.7*sin(34*t)*t+.31*exp(-37*t)
        z=(sin(p)+.28*sin(p*2)+.13*sin(p*3)+.07*sin(p*4))*(1-.43*t/d)
    if kind=="bell":
        z=(sin(p)+.5*sin(p*2.72)*exp(-10*t)+.24*sin(p*4.25))*exp(-4*t/d)
    if kind=="string":
        z=(sin(p)+.47*sin(2*p)+.31*sin(3*p)+.23*sin(4*p))*exp(-8*t/d)
    add(music,at,z*env(t,.02 if kind=="reed" else .002,.04),g,pan)
def drum(at,bass,g):
    t=axis(.32)
    f=93 if bass else 264
    p=tau*(f*t+1.65*(1-exp(-65*t)))
    a=sin(p)*exp(-17*t)+.5*sin(1.95*p)*exp(-23*t)+.24*sin(3.02*p)*exp(-27*t)
    a+=noise(t,4)*.3*exp(-66*t)
    add(music,at,a*env(t,.001,.01),g,-.18 if bass else .18)
def shake(at,g):
    t=axis(.125)
    z=noise(t)
    add(music,at,np.diff(z,prepend=0)*env(t,.01,.012)*exp(-30*t),g,.39)
# Each five-second cue has a separate metre, arranged to land on shot changes.
themes=[
[62,66,69,71,69,66,64,62,64,66,69,73,74,73,69,66,64,69,66,62],
[62,None,65,69,67,None,65,62,61,62,65,None,69,68,69,None],
[62,65,69,None,70,69,65,64,62,None,65,67,68,69,74,None,73,69,65,None],
[62,62,None,None,None,None,75,74,72,None,None,None,None,None,None,None,62,66,69,73],
[74,73,71,69,66,69,71,73,74,69,66,62,64,66,67,69,71,73,74,76,78,None,None,None,57,None,54,None],
[50,None,54,57,62,None,61,59,57,59,61,None,62,66,64,62],
[62,None,65,None,69,70,69,68,69,None,74,None,66,69,73,74,78,76,74,69],
[74,73,71,69,66,None,None,55,54,52,None,None,62,66,69,74,71,73,74,None]]
for scene,melody in enumerate(themes):
    dt=5/len(melody)
    for i,n in enumerate(melody):
        at=5*scene+i*dt
        if n is None:continue
        sneak=scene in (1,2,6)
        rootnote=[38,38,43,45,38][min(4,int(i*5/len(melody)))]
        if i%2==0:
            note(at,rootnote+7*(i%4==2),dt*2,.125,"bass")
            drum(at,i%4==0,.146)
        if i%4 in (1,3):
            for h in [0,7,12]:note(at,rootnote+12+h,dt*1.12,.051,"string",-.38)
        if i%4==3:drum(at+dt*.47,False,.059)
        shake(at+dt*.51,.017 if sneak else .028)
        note(at,n+12,dt*1.84,.13 if sneak else .092,"string" if sneak else "pluck",.14)
        if scene in (0,4,7) and i%4 in (0,2,3):note(at,n+12,dt*.85,.056,"reed",-.26)
        if i%5==2:note(at,n+24,.46,.026,"bell",.36)
for i,n in enumerate([62,66,69,74,78,81]):
    note(39.24+i*.065,n,.72-i*.056,.116,"bell",.25*sin(i))
    note(39.24+i*.065,n-12,.62-i*.047,.105,"pluck")
drum(39.53,True,.18)
def swoop(at,f,g,d=.18,amp=.15,pan=0,vib=0):
    t=axis(d)
    p=tau*np.cumsum(f+(g-f)*(t/d)+vib*sin(t*49))/R
    add(fx,at,env(t,.011,min(.061,d*.42))*(sin(p)+.21*sin(2*p)+.08*sin(3*p)),amp,pan)
def hiss(at,d,g=.05,pan=0,k=24):
    t=axis(d)
    add(fx,at,noise(t,k)*sin(pi*t/d)**1.7,g,pan)
def whoosh(at,d=.42,pan=.45):
    hiss(at,d,.105,pan,62);hiss(at+.076,d*.62,.044,-pan,9)
    swoop(at,384,94,d,.048,pan)
def hit(at,f=128,amp=.28,pan=0):
    t=axis(.34)
    add(fx,at,(sin(tau*(f*t+3*(1-exp(-34*t))))+.46*noise(t,32))*exp(-16*t)*env(t,.003,.04),amp,pan)
def foot(at,p=0,tiny=False):
    hit(at,260 if tiny else 115,.087 if tiny else .146,p)
    hiss(at,.058,.052,p,9)
    if tiny:swoop(at+.013,654,770,.057,.066,p)
def chime(at):
    for i,n in enumerate([83,86,90]):swoop(at+i*.067,hz(n),hz(n)+8,.21,.052,.35)
def pop(at):
    swoop(at,370,1250,.102,.26);hit(at,145,.135)
def shock(at):
    for f in [184,233,294,349]:
        swoop(at,f*1.38,f,.38,.091,0,7)
    hit(at)
def chatter(at,n,pan,pitch=1):
    for i in range(n):
        d=.09+rng.random()*.055
        f=pitch*(521+rng.random()*207)
        t=axis(d)
        p=tau*np.cumsum(f*(.77+.37*sin(pi*t/d)))/R
        add(fx,at+i*.153,env(t,.013,.045)*(sin(p)+.47*sin(2*p)+.15*sin(3*p)+.08*noise(t,6)),.105,pan)
def chew(at):
    for i in range(5):
        hiss(at+.03*i,.042,.09-i*.009,.28,2+i*2)
    swoop(at+.02,223,145,.16,.12,.32,14)
# Street bed, auto horn, birds, kettle, flowing tea
for i in range(8):
    hiss(5*i,4.99,.013,-.4,83);hiss(5*i,4.99,.009,.49,45)
for at in [.22,.39,21.5,31.86]:
    for f in [375,469]:swoop(at,f,f-7,.126,.038,.5)
for at in [2.81,3.12,25.04,30.25]:
    swoop(at,1870,2900,.094,.024,-.51);swoop(at+.1,2310,1652,.13,.025,-.54)
hiss(.68,3.15,.058,-.28,7)
for j in range(36):
    at=.94+j*.072
    swoop(at,393+340*rng.random(),671+rng.random()*410,.057,.041,.23)
swoop(1.17,807,1485,1.13,.064,-.39,23)
swoop(2.29,1485,1218,.34,.055,-.39,20)
for at in [4.42,6.24]:
    hit(at,190,.114)
    for f in [1220,1842,2540]:swoop(at,f,f,.125,.039)
for j in range(6):hiss(6.9+.135*j,.12,.066,0,11)
swoop(7.62,431,1100,.23,.13)
t=axis(1.06)
add(fx,8.01,(sin(620*t+3*sin(34*t))+.67*sin(943*t+4*sin(38*t))+.33*noise(t,28))*env(t,.14,.31)*(.75+.25*sin(39*t)),.13)
chime(9.13);chatter(9.43,2,.47)
whoosh(10.12,.42,-.4)
for i in range(7):foot(10.68+i*.273,.64-i*.08,True)
pop(13.11);whoosh(13.6);chatter(13.84,3,.61)
shock(15.86);pop(16.61)
# Hindi voice from a local eSpeak NG Hindi voice, aligned to the open jaw.
with wave.open(str(out/'hindi.wav'),'rb') as w:
    raw=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2')/32768
    sr=w.getframerate()
voice=np.interp(axis(len(raw)/sr)*sr,np.arange(len(raw)),raw)
voice=np.tanh(2.25*voice)
add(vox,16.92,voice,.66);add(vox,17.005,voice,.061,.23)
t=axis(.42)
add(fx,17.94,(sin(1921*t)+noise(t,4)*.31)*sin(131*t)*env(t),.111,.54)
whoosh(18.89);chatter(19.37,3,.47)
for i in range(21):
    foot(20+i*.162,-.32)
    if i<17 and not 6<=i<=13:foot(20.07+i*.163,.35,True)
swoop(21.04,340,1420,.49,.135,.34)
swoop(21.75,1370,404,.47,.092,.44)
swoop(22.24,284,917,.39,.13,-.32)
swoop(22.72,900,197,.34,.118,-.3)
swoop(23.29,403,1634,.28,.178);swoop(23.57,1634,120,.392,.18)
hit(23.97,71,.46);hiss(23.94,.21,.106);chime(24.29)
for i in range(8):foot(25.08+i*.176,.25,True)
swoop(26.35,510,1100,.28,.092);hit(26.93,179,.155,.4)
for i in range(6):
    at=26.5+i*.55
    hiss(at,.27,.091,-.35,10);swoop(at,217,117,.19,.108,-.37,6)
for at in [28.035,28.49,28.91,29.41]:chew(at)
chatter(29.63,2,.53)
chime(30.64);swoop(30.95,441,920,.34,.111,.4)
shock(31.69)
for i in range(10):foot(32.79+i*.16,-i*.064)
whoosh(33.21,.53,-.59);chatter(34.09,4,.48)
for at in [35.12,35.43,35.91,36.77,37.24]:chew(at)
swoop(35.67,534,1271,.29,.13);shock(36.11)
swoop(37.3,934,95,.727,.154,0,37);hit(38.035,68,.39)
for i in range(4):chatter(38.06+i*.07,8,-.62+i*.39,.63+i*.164)
for at in [38.3,38.82,39.26]:pop(at)
# Stereo reflections, speech ducking and a smooth peak limiter.
for delay,amount in [(.089,.09),(.157,.059),(.23,.044)]:
    k=round(R*delay);music[k:]+=amount*music[:-k,::-1]
def gate(a,b,d=.095):return np.clip((T-a)/d,0,1)*np.clip((b-T)/d,0,1)
music*=((1-.8*gate(16.78,19.03))*(1-.68*gate(15.76,16.36))*(1-.41*gate(23.22,24.24))*(1-.65*gate(36,38.26)))[:,None]
fx*=((1-.57*gate(16.81,18.88)))[:,None]
master=np.tanh(1.48*(.83*music+.91*fx+vox))*.955*gate(0,40,.028)[:,None]
write("music",music);write("effects",fx);write("dialogue",vox);write("mix",master)
story=json.loads((out.parent/'storyboard.json').read_text(encoding='utf8'))
cues=dict(hz=R,channels=2,samples=N,duration=N/R,voice="eSpeak NG Hindi",dialogue=story['dialogue'],speech_start=16.92,speech_end=16.92+len(voice)/R,peak_dBFS=20*np.log10(abs(master).max()),rms_dBFS=20*np.log10(np.sqrt(np.mean(master**2))),score_seconds=time.perf_counter()-start,events=[dict(e,sample=round(e["time"]*R)) for s in story["scenes"] for e in s["cues"]])
(out/'cues.json').write_text(json.dumps(cues,ensure_ascii=False,indent=2),encoding='utf8')
print('Audio',cues['duration'],cues['peak_dBFS'],cues['rms_dBFS'])
