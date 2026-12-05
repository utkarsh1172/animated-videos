"""Local speech generation with eSpeak NG's synchronous PCM callback."""
from pathlib import Path
import ctypes as c
import numpy as np
import wave
root=Path(__file__).resolve().parent
folder=root/"node_modules/voice/espeakng_loader"
out=root.parent/"outputs/monkey_samosa/audio"
lib=c.CDLL(str(folder/"espeak-ng.dll"))
rate=lib.espeak_Initialize(2,0,str(folder).encode(),32768)
if rate<=0 or lib.espeak_SetVoiceByName(b"hi")!=0: raise RuntimeError("Hindi voice unavailable")
parts=[]
@c.CFUNCTYPE(c.c_int,c.POINTER(c.c_short),c.c_int,c.c_void_p)
def receive(samples,count,events):
    if count and samples: parts.append(np.ctypeslib.as_array(samples,(count,)).copy())
    return 0
lib.espeak_SetSynthCallback(receive)
def say(text,speed,pitch):
    parts.clear()
    for code,value in [(1,speed),(2,118),(3,pitch),(4,80)]:lib.espeak_SetParameter(code,value,0)
    data=text.encode("utf8")
    if lib.espeak_Synth(data,len(data)+1,0,1,0,1,None,None): raise RuntimeError("Speech synthesis failed")
    lib.espeak_Synchronize()
    a=np.concatenate(parts).astype(np.float64)
    where=np.where(abs(a)>90)[0]
    return a[max(0,where[0]-200):where[-1]+450]
a=say("अरे ओ बंदर!",169,48)
b=say("मेरा समोसा!",158,41)
print('Hindi phrases',len(a)/rate,len(b)/rate)
pcm=np.concatenate([a,np.zeros(round(rate*.095)),b])
with wave.open(str(out/'hindi.wav'),'wb') as w:
    w.setparams((1,2,rate,0,"NONE",""))
    w.writeframes((pcm*26000/max(abs(pcm))).astype("<i2").tobytes())
