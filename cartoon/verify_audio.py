from pathlib import Path
import json,wave
import numpy as np
import av
out=Path(__file__).resolve().parent.parent/"outputs/monkey_samosa"
r=json.loads((out/"render_report.json").read_text(encoding="utf8"))
with wave.open(str(out/"audio/mix.wav"),"rb") as w:
    master=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").reshape(-1,2)[:,0]/32768
with av.open(str(out/"final_video.mp4")) as c:
    samples=np.concatenate([f.to_ndarray() for f in c.decode(audio=0)],axis=1)
assert samples.shape==(2,len(master))
# Compare each decoded cue neighborhood with its pre-encode stereo mix.
errors=[]
for cue in r["audio"]["events"]:
    k=max(2400,min(len(master)-9000,cue["sample"]))
    part=master[k:k+6000]
    search=samples[0,k-2000:k+8000].astype(float)
    score=np.correlate(search,part,mode="valid")
    energy=np.r_[0.,np.cumsum(search**2)]
    score/=np.sqrt((energy[len(part):]-energy[:-len(part)])*np.dot(part,part)+1.e-15)
    assert score.max()>.92,(cue["event"],score.max())
    errors.append(int(np.argmax(score)-2000))
result=dict(decoded_samples_per_channel=samples.shape[1],decoded_peak=float(abs(samples).max()),cue_count=len(errors),max_audio_offset_ms=max(map(abs,errors))/48,stationary_comparison="Temporal standard deviation of grayscale intensity over the two-second fixed-camera test",notes="Synthesized Hindi, speech bubble for clarity. Measured offsets compare AAC to the scheduled mix, not phoneme alignment.")
assert result["max_audio_offset_ms"]<1 and result["decoded_peak"]<1
r["decoded_audio_qa"]=result
(out/"render_report.json").write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf8")
print(result)
