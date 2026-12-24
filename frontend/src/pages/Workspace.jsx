import React, { useEffect, useState } from 'react';
import { ArrowDown, ArrowRight, ArrowUp, CheckCircle2, Clapperboard, Download, Film, Play, Plus, RefreshCw, Save, WandSparkles } from 'lucide-react';
import { api, post, put } from '../api';

const displayTime = seconds => `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`;

export function Dashboard({ projects, project, health, jobs, openProject, navigate }) {
  const complete = jobs.filter(job => job.state === 'completed').length;
  return <div className="page-stack"><div className="page-heading"><div><h1>Welcome to your studio</h1><p>Bring Monu's storybook world to life, one shot at a time.</p></div><button className="button primary" onClick={() => navigate('Story')}><WandSparkles size={16}/> New story</button></div>
    <div className="welcome-band"><div><span className="kicker">YOUR CURRENT PROJECT</span><h2>{project?.title || 'Choose a project'}</h2><p>{project?.idea || 'Create a story to begin planning.'}</p><button className="button light" onClick={() => navigate('Storyboard')} disabled={!project}>Open storyboard <ArrowRight size={16}/></button></div><div className="book-art" aria-hidden="true"><div className="book-page"><span>MONU</span><strong>Storybook<br/>Universe</strong><i>✦</i></div></div></div>
    <div className="metric-row"><div><span>CHARACTER</span><strong>{health?.character_approved ? 'Approved' : 'Awaiting review'}</strong><small>Monu · monu_v1</small></div><div><span>COMPLETED SHOTS</span><strong>{complete}</strong><small>in this project</small></div><div><span>FREE STORAGE</span><strong>{health?.free_disk_gib ?? '—'} <em>GiB</em></strong><small>available locally</small></div></div>
    <div className="panel projects-panel"><div className="section-title"><div><h2>Recent projects</h2><p>Your stories and tests are saved locally.</p></div><button className="text-button" onClick={() => navigate('Story')}>Create story <ArrowRight size={15}/></button></div>
      <div className="project-list">{projects.map(p => <button key={p.id} onClick={() => { openProject(p.id); navigate('Storyboard'); }}><span className="project-icon"><Film size={20}/></span><span><strong>{p.title}</strong><small>{p.genre || 'Story'} · {p.ratio || '16:9'} · {p.fps || 24} fps</small></span><ArrowRight size={17}/></button>)}</div>
    </div>
  </div>;
}

export function Storyboard({ project, selectedShot, setSelectedShot, characters, refreshProject, navigate, notify }) {
  const shot = project?.shots?.find(s => s.id === selectedShot) || project?.shots?.[0];
  const [form, setForm] = useState(null);
  useEffect(() => { if (shot) setForm({ ...shot }); }, [shot?.id, shot?.title, shot?.duration, shot?.environment, shot?.action, shot?.emotion, shot?.camera, shot?.dialogue, shot?.narration, shot?.preset]);
  if (!project || !form) return <div className="empty-screen">Create or select a project to edit a storyboard.</div>;
  let start = 0; const total = project.shots.reduce((sum, item) => sum + Number(item.duration), 0);
  async function save() {
    try { await put(`/projects/${project.id}/shots/${shot.id}`, form); await refreshProject(); notify('Shot saved. Its prior selected clip was cleared.'); }
    catch (err) { notify(err.message, true); }
  }
  async function addShot() {
    const draft = { title: 'New shot', duration: 10, environment: form.environment, action: 'Describe the visible action.', emotion: 'Curious and expressive.', camera: 'A gentle, motivated camera movement.', dialogue: '', narration: '', preset: form.preset, character_ids: form.character_ids || ['monu_v1'] };
    try { const updated = await post(`/projects/${project.id}/shots`, draft); await refreshProject(); setSelectedShot(updated.shots.at(-1).id); notify('New shot added.'); }
    catch (err) { notify(err.message, true); }
  }
  async function move(direction) {
    try { await post(`/projects/${project.id}/shots/${shot.id}/move`, { direction }); await refreshProject(); notify('Shot order updated.'); }
    catch (err) { notify(err.message, true); }
  }
  const field = key => ({ value: form[key] ?? '', onChange: e => setForm({ ...form, [key]: key === 'duration' ? Number(e.target.value) : e.target.value }) });
  return <div className="page-stack"><div className="page-heading"><div><h1>{project.title}</h1><p>Storyboard · {project.shots.length} shots · {displayTime(total)}</p></div><div className="action-row"><button className="button secondary" onClick={save}><Save size={16}/> Save shot</button><button className="button primary" onClick={() => navigate('Generate')}><Play size={16}/> Prepare generation</button></div></div>
    <div className="workspace-grid"><div className="page-stack compact"><div className="tabs"><button className="active">Storyboard <span>{project.shots.length}</span></button><button onClick={() => navigate('Characters')}>Characters</button><button onClick={() => navigate('Story')}>Story</button></div>
      <div className="panel continuity-strip"><span className="round-icon"><Clapperboard size={17}/></span><div><strong>Visual continuity</strong><small>{project.continuity || 'Review the character and environment references.'}</small></div></div>
      {project.language_warnings?.length > 0 && <div className="panel continuity-strip"><span className="round-icon">!</span><div><strong>Review the original local draft</strong>{project.language_warnings.map(w => <small className="warning-text" key={w}>{w}</small>)}<small>Review every dialogue line for meaning and natural Hindi.</small></div></div>}
      <div className="panel shot-table"><div className="shot-table-head"><span>#</span><span>SHOT / TIMELINE</span><span>ACTION</span><span>DURATION</span></div>
        {project.shots.map((item, i) => { const at = start; start += Number(item.duration); return <button key={item.id} className={`shot-row ${shot.id === item.id ? 'active' : ''}`} onClick={() => setSelectedShot(item.id)}><span className="shot-number">{String(i + 1).padStart(2, '0')}</span><span className="shot-name"><span className="thumbnail"><Film size={21}/></span><span><strong>{item.title}</strong><small>{displayTime(at)} – {displayTime(start)}</small></span></span><span className="shot-action">{item.action}</span><span className="duration-chip">{displayTime(Number(item.duration))}</span></button>; })}
      </div><div className="action-row"><button className="button secondary" onClick={addShot}><Plus size={15}/> Add shot</button><button className="button secondary" onClick={() => move(-1)} disabled={shot.ordinal <= 1}><ArrowUp size={15}/> Move up</button><button className="button secondary" onClick={() => move(1)} disabled={shot.ordinal >= project.shots.length}><ArrowDown size={15}/> Move down</button></div>
      <div className="panel form-panel"><div className="section-title"><div><h2>Edit shot</h2><p>Describe visible action; the storybook style is applied automatically.</p></div></div><label>Action<textarea rows="4" {...field('action')}/></label><div className="form-grid"><label>Environment<textarea rows="3" {...field('environment')}/></label><label>Emotion<textarea rows="3" {...field('emotion')}/></label></div><label>Narration<textarea rows="2" {...field('narration')}/></label><label>Dialogue<textarea rows="2" {...field('dialogue')}/></label><div><strong className="muted">Characters in this shot</strong><div className="action-row character-checks"><label className="check-line"><input type="checkbox" checked disabled/> Monu</label>{characters.filter(c => c.id !== 'monu_v1').map(c => <label className="check-line" key={c.id}><input type="checkbox" checked={(form.character_ids || ['monu_v1']).includes(c.id)} onChange={e => setForm({...form, character_ids: e.target.checked ? [...(form.character_ids || ['monu_v1']), c.id] : (form.character_ids || []).filter(id => id !== c.id)})}/>{c.name}</label>)}</div><small className="muted">Every selected character needs an approved reference before generation.</small></div></div>
    </div><aside className="panel inspector"><div className="section-title"><div><h2>Shot details</h2><p>Shot {shot.ordinal} of {project.shots.length}</p></div><Clapperboard size={20}/></div><div className="preview-frame">{shot.selected_job_id ? <video controls src={`/api/jobs/${shot.selected_job_id}/video`} /> : <div className="empty-media"><Play size={27}/><strong>No generated clip</strong><span>Complete the reference review before generating.</span></div>}</div><label>Title<input {...field('title')}/></label><label>Duration (seconds)<input type="number" min="4" max="15" {...field('duration')}/></label><label>Camera<textarea rows="3" {...field('camera')}/></label><label>Lighting<select {...field('preset')}>{['MORNING','AFTERNOON','HAPPY','EMOTIONAL','MYSTERY','NIGHT','ADVENTURE'].map(x => <option key={x}>{x}</option>)}</select></label><button className="button secondary full" onClick={save}><Save size={16}/> Save changes</button></aside></div>
  </div>;
}

export function Generate(props) {
  const [provider, setProvider] = useState('local');
  return <div className="page-stack"><div className="tabs"><button className={provider === 'local' ? 'active' : ''} onClick={() => setProvider('local')}>Local workflow</button><button className={provider === 'hosted' ? 'active' : ''} onClick={() => setProvider('hosted')}>MiniMax hosted · optional</button></div>{provider === 'local' ? <LocalGenerate {...props}/> : <HostedGenerate {...props}/>}</div>;
}

function LocalGenerate({ project, selectedShot, assets, characters, jobs, refresh, notify }) {
  const shot = project?.shots?.find(s => s.id === selectedShot) || project?.shots?.[0];
  const [plan, setPlan] = useState(null);
  const [motion, setMotion] = useState(null);
  const [motionText, setMotionText] = useState('');
  const [capabilities, setCapabilities] = useState(null);
  const [environment, setEnvironment] = useState('');
  const [environmentLayers, setEnvironmentLayers] = useState({});
  const [rigs, setRigs] = useState([]);
  const [rigId, setRigId] = useState('');
  const [quality, setQuality] = useState('preview');
  const [renderCheck, setRenderCheck] = useState(null);
  const [allowStorage, setAllowStorage] = useState(false);
  const [birdBody, setBirdBody] = useState('');
  const [birdLeftWing, setBirdLeftWing] = useState('');
  const [birdRightWing, setBirdRightWing] = useState('');
  const [birdMovement, setBirdMovement] = useState('idle');
  const [birdX, setBirdX] = useState(0.7);
  const [birdY, setBirdY] = useState(0.8);
  const [birdEndX, setBirdEndX] = useState(0.9);
  const [birdEndY, setBirdEndY] = useState(0.25);
  const [busy, setBusy] = useState(false);
  const [motionBusy, setMotionBusy] = useState(false);
  useEffect(() => {
    setPlan(null);
    setMotion(null);
    setMotionText('');
    if (!project?.id || !shot?.id) return;
    let active = true;
    api(`/projects/${project.id}/shots/${shot.id}/local-plan`).then(value => { if (active) setPlan(value); }).catch(err => { if (active) notify(err.message, true); });
    api(`/projects/${project.id}/shots/${shot.id}/animation-plan`).then(value => {
      if (active) { setMotion(value); setMotionText(value.plan ? JSON.stringify(value.plan, null, 2) : ''); }
    }).catch(err => { if (active) notify(err.message, true); });
    api('/local-animation/capabilities').then(value => { if (active) setCapabilities(value); }).catch(err => { if (active) notify(err.message, true); });
    return () => { active = false; };
  }, [project?.id, shot?.id, shot?.revision, notify]);
  useEffect(() => {
    let active = true;
    api('/characters/monu_v1/rigs').then(value => { if (active) setRigs(value); }).catch(err => { if (active) notify(err.message, true); });
    return () => { active = false; };
  }, [notify]);
  useEffect(() => { setRenderCheck(null); setAllowStorage(false); }, [environment, environmentLayers, rigId, quality, motionText, project?.id, shot?.id, shot?.revision]);
  if (!shot) return <div className="empty-screen">Select a storyboard shot first.</div>;
  const approved = assets.filter(a => a.purpose === 'environment' && a.approved);
  const monuApproved = characters.some(c => c.id === 'monu_v1' && c.approved_sha256);
  const monuHash = characters.find(c => c.id === 'monu_v1')?.approved_sha256;
  const approvedRigs = rigs.filter(rig => rig.approved_sha256 === rig.sha256 && rig.reference_sha256 === monuHash);
  const approvedSprites = assets.filter(asset => asset.purpose === 'sprite' && asset.approved);
  async function importClip(event) {
    const file = event.target.files?.[0]; event.target.value = '';
    if (!file || !plan) return;
    const form = new FormData();
    form.append('file', file); form.append('environment_asset_id', environment); form.append('source_revision', plan.source_revision);
    setBusy(true);
    try { await api(`/projects/${project.id}/shots/${shot.id}/import-local-video`, { method: 'POST', body: form }); await refresh(); notify('Local clip imported. Review it in Timeline before export.'); }
    catch (err) { notify(err.message, true); } finally { setBusy(false); }
  }
  async function generateMotion() {
    setMotionBusy(true);
    try {
      const value = await post(`/projects/${project.id}/shots/${shot.id}/animation-plan/generate`, { model: 'qwen2.5:1.5b' });
      setMotion(value); setMotionText(JSON.stringify(value.plan, null, 2));
      notify('Plan generated locally. Review the actions and save it when ready.');
    } catch (err) { notify(err.message, true); } finally { setMotionBusy(false); }
  }
  async function saveMotion() {
    setMotionBusy(true);
    try {
      let edited;
      try { edited = JSON.parse(motionText); } catch { throw new Error('Motion plan must be valid JSON.'); }
      const value = await put(`/projects/${project.id}/shots/${shot.id}/animation-plan`, { source_revision: motion.source_revision, plan: edited });
      setMotion(value); setMotionText(JSON.stringify(value.plan, null, 2)); notify('Motion plan saved for this shot.');
    } catch (err) { notify(err.message, true); } finally { setMotionBusy(false); }
  }
  let editedMotion = null;
  try { editedMotion = motionText ? JSON.parse(motionText) : null; } catch { /* The advanced editor can temporarily contain incomplete JSON. */ }
  const planSaved = !!motion?.plan && !motion.stale && !motion.draft && JSON.stringify(editedMotion) === JSON.stringify(motion.plan);
  const selectedLayers = Object.fromEntries((editedMotion?.environmental_motion || []).filter(name => environmentLayers[name]).map(name => [name, environmentLayers[name]]));
  const renderBody = { rig_id: rigId, environment_asset_id: environment, environment_layers: selectedLayers, quality, allow_large_working_space: allowStorage };
  const localJobs = (jobs || []).filter(job => job.shot_id === shot.id && job.request?.provider === 'local_godot');
  const activeJob = localJobs.find(job => ['queued', 'paused_queued', 'processing', 'validating', 'pausing', 'paused', 'cancel_requested'].includes(job.state));
  async function checkRender() {
    setBusy(true);
    try {
      const result = await post(`/projects/${project.id}/shots/${shot.id}/local-render/check`, renderBody);
      setRenderCheck(result); notify('The shot is ready for a local render.');
    } catch (err) { setRenderCheck(null); notify(err.message, true); } finally { setBusy(false); }
  }
  async function renderShot() {
    setBusy(true);
    try {
      await post(`/projects/${project.id}/shots/${shot.id}/local-render`, renderBody);
      setRenderCheck(null); await refresh(); notify('Local render queued. Track it in Timeline.');
    } catch (err) { notify(err.message, true); } finally { setBusy(false); }
  }
  function changeAction(trackIndex, actionIndex, field, value) {
    setMotionText(previous => {
      try {
        const draft = JSON.parse(previous);
        const track = draft.characters[trackIndex]; const action = track.actions[actionIndex];
        const before = { ...action };
        action[field] = field === 'animation' ? value : Number(value);
        if (field === 'animation') action.travel_x = value === 'walk' ? (before.animation === 'walk' ? before.travel_x : 0.18) : 0;
        const linked = item => item.character_id === track.character_id && item.prop === 'cup' && item.action === 'pour'
          && item.start === before.start && item.end === before.end;
        draft.object_interactions = (draft.object_interactions || []).filter(item => !(before.animation === 'pour_water' && linked(item)));
        if (action.animation === 'pour_water') draft.object_interactions.push({ start: action.start, end: action.end, prop: 'cup', action: 'pour', character_id: track.character_id });
        return JSON.stringify(draft, null, 2);
      } catch { return previous; }
    });
  }
  function changeTrack(trackIndex, field, value) {
    setMotionText(previous => {
      try {
        const draft = JSON.parse(previous); const track = draft.characters[trackIndex];
        if (field === 'facing') track.facing = value;
        else track.position[field] = Number(value);
        return JSON.stringify(draft, null, 2);
      } catch { return previous; }
    });
  }
  function changeCamera(value) {
    setMotionText(previous => {
      try { const draft = JSON.parse(previous); draft.camera.movement = value; return JSON.stringify(draft, null, 2); }
      catch { return previous; }
    });
  }
  function removeAction(trackIndex, actionIndex) {
    setMotionText(previous => {
      try {
        const draft = JSON.parse(previous); const track = draft.characters[trackIndex]; const action = track.actions[actionIndex];
        if (track.actions.length <= 1) return previous;
        track.actions.splice(actionIndex, 1);
        if (action.animation === 'pour_water') draft.object_interactions = (draft.object_interactions || []).filter(item =>
          !(item.character_id === track.character_id && item.prop === 'cup' && item.action === 'pour' && item.start === action.start && item.end === action.end));
        return JSON.stringify(draft, null, 2);
      } catch { return previous; }
    });
  }
  function addAction(trackIndex) {
    setMotionText(previous => {
      try {
        const draft = JSON.parse(previous); const track = draft.characters[trackIndex];
        const start = track.actions.at(-1)?.end ?? 0;
        if (start >= draft.duration_seconds) return previous;
        track.actions.push({ animation: 'idle', start, end: draft.duration_seconds, travel_x: 0 });
        return JSON.stringify(draft, null, 2);
      } catch { return previous; }
    });
  }
  function editExpression(trackIndex, index, field, value) {
    setMotionText(previous => {
      try {
        const draft = JSON.parse(previous);
        draft.characters[trackIndex].emotions[index][field] = field === 'time' ? Number(value) : value;
        return JSON.stringify(draft, null, 2);
      } catch { return previous; }
    });
  }
  function addWindmill() {
    setMotionText(previous => {
      try {
        const draft = JSON.parse(previous);
        draft.object_interactions.push({ start: 0, end: draft.duration_seconds, prop: 'windmill', action: 'hold', character_id: 'monu_v1' });
        return JSON.stringify(draft, null, 2);
      } catch { return previous; }
    });
  }
  function removeInteraction(index) {
    setMotionText(previous => {
      try { const draft = JSON.parse(previous); draft.object_interactions.splice(index, 1); return JSON.stringify(draft, null, 2); }
      catch { return previous; }
    });
  }
  function clearEnvironmentMotion() {
    setMotionText(previous => {
      try { const draft = JSON.parse(previous); draft.environmental_motion = []; return JSON.stringify(draft, null, 2); }
      catch { return previous; }
    });
  }
  function setSparrow() {
    setMotionText(previous => {
      try {
        const draft = JSON.parse(previous); const duration = draft.duration_seconds;
        const destination = { x: Number(birdEndX), y: Number(birdEndY) };
        const actions = birdMovement === 'idle' ? [{ animation: 'idle', start: 0, end: duration, destination: null }]
          : birdMovement === 'fly' ? [{ animation: 'fly', start: 0, end: duration, destination }]
            : [{ animation: 'drink', start: 0, end: duration * 0.4, destination: null },
               { animation: 'fly', start: duration * 0.4, end: duration, destination }];
        draft.actors = [{ actor_id: 'sparrow', body_asset_id: birdBody, left_wing_asset_id: birdLeftWing,
          right_wing_asset_id: birdRightWing, position: { x: Number(birdX), y: Number(birdY) },
          left_wing_pivot: { x: 0.35, y: 0.5 }, right_wing_pivot: { x: 0.65, y: 0.5 }, size: 0.14, facing: 'right', actions }];
        return JSON.stringify(draft, null, 2);
      } catch { return previous; }
    });
  }
  function removeSparrow() {
    setMotionText(previous => {
      try { const draft = JSON.parse(previous); draft.actors = []; return JSON.stringify(draft, null, 2); }
      catch { return previous; }
    });
  }
  function addMouthCue() {
    setMotionText(previous => {
      try {
        const draft = JSON.parse(previous); const cues = draft.mouth_cues || [];
        const start = cues.at(-1)?.end ?? 0;
        if (start + 0.2 > draft.duration_seconds) return previous;
        cues.push({ start, end: Math.min(draft.duration_seconds, start + 0.2) });
        draft.mouth_cues = cues; return JSON.stringify(draft, null, 2);
      } catch { return previous; }
    });
  }
  function editMouthCue(index, field, value) {
    setMotionText(previous => {
      try { const draft = JSON.parse(previous); draft.mouth_cues[index][field] = Number(value); return JSON.stringify(draft, null, 2); }
      catch { return previous; }
    });
  }
  function removeMouthCue(index) {
    setMotionText(previous => {
      try { const draft = JSON.parse(previous); draft.mouth_cues.splice(index, 1); return JSON.stringify(draft, null, 2); }
      catch { return previous; }
    });
  }
  return <div className="page-stack"><div className="page-heading"><div><h1>Local video workflow</h1><p>{shot.title} · {shot.duration} seconds · {project.ratio}</p></div><span className="status">No API key</span></div>
    <div className="generation-grid"><div className="panel form-panel"><div className="section-title"><div><h2>Render locally</h2><p>Godot animates the approved layered artwork using the saved motion plan.</p></div><Film size={20}/></div>
      <p className="warning-text">{capabilities?.godot_detected ? 'Experimental cutout renderer: review joint movement, bird movement and prop placement.' : 'Godot was not detected. Install it before rendering.'} Mouth timing is approximate, not phoneme aligned.</p>
      <p className="muted">Approve Monu's revised sheet, a layered rig and an environment in Characters. Render and review the 10-second windmill test before episode shots.</p>
      <label>Approved environment<select value={environment} onChange={e => { setEnvironment(e.target.value); setEnvironmentLayers({}); }}><option value="">Select a reviewed image</option>{approved.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
      {(editedMotion?.environmental_motion || []).map(name => <label key={name}>Approved {name} PNG layer<select value={environmentLayers[name] || ''} onChange={e => setEnvironmentLayers({ ...environmentLayers, [name]: e.target.value })}><option value="">Select a transparent overlay</option>{approved.filter(a => a.name.toLowerCase().endsWith('.png')).map(a => <option key={a.id} value={a.id}>{a.name}</option>)}</select></label>)}
      {(editedMotion?.environmental_motion || []).length > 0 && <small className="muted">Each overlay must have transparency and the same dimensions as the approved background. Movement is a subtle sway or drift.</small>}
      <label>Approved layered rig<select value={rigId} onChange={e => setRigId(e.target.value)}><option value="">Select a reviewed rig</option>{approvedRigs.map(rig => <option key={rig.id} value={rig.id}>{rig.name} · {rig.manifest.facing}</option>)}</select></label>
      <label>Render quality<select value={quality} onChange={e => setQuality(e.target.value)}><option value="preview">Preview · {project.ratio === '9:16' ? '360 × 640' : '640 × 360'}</option><option value="final">Final · {project.ratio === '9:16' ? '1080 × 1920' : '1920 × 1080'}</option></select></label>
      <button className="button secondary" onClick={checkRender} disabled={busy || !!activeJob || !capabilities?.godot_detected || !monuApproved || !environment || !rigId || !planSaved}><CheckCircle2 size={16}/> Check shot before rendering</button>
      {!planSaved && <small className="muted">Save the current motion plan before checking this shot.</small>}
      {renderCheck && <div className="estimate"><div><span>ESTIMATED TEMPORARY SPACE</span><strong>{(renderCheck.estimated_working_bytes / 1024**3).toFixed(2)} GiB</strong></div><small>{renderCheck.width} × {renderCheck.height} · {renderCheck.fps} fps. The app also keeps 2 GiB free.</small></div>}
      {renderCheck?.estimated_working_bytes >= 512 * 1024**2 && <label className="check-line"><input type="checkbox" checked={allowStorage} onChange={e => setAllowStorage(e.target.checked)}/> I approve using the estimated temporary working space for this render.</label>}
      <button className="button primary" onClick={renderShot} disabled={busy || !!activeJob || !renderCheck || (renderCheck.estimated_working_bytes >= 512 * 1024**2 && !allowStorage)}><Play size={16}/> Render this shot locally</button>
      {activeJob && <p className="muted">Local render: {activeJob.state.replaceAll('_', ' ')}{activeJob.usage?.total_frames ? ` · ${activeJob.usage.frame}/${activeJob.usage.total_frames} frames` : ''}. Open Timeline to cancel or review it.</p>}
      <details><summary>Import a separately rendered clip</summary>
      <label className="button secondary upload-button"><Plus size={16}/> {busy ? 'Checking clip…' : 'Import silent local MP4'}<input type="file" accept="video/mp4" disabled={busy || !environment || !monuApproved || !plan} onChange={importClip}/></label>
      <small className="muted">Import requires approved references and a silent MP4 matching this shot's duration. The app cannot verify which references an external renderer used.</small></details>
      {!monuApproved && <p className="warning-text">Approve Monu's character sheet in Characters first.</p>}
    </div><div className="panel prompt-panel"><div className="section-title"><div><h2>Local visual prompt</h2><p>Prepared from the storyboard and permanent storybook style.</p></div></div>{plan ? <><pre>{plan.prompt}</pre><div className="eyebrow-label">NEGATIVE PROMPT</div><pre>{plan.negative_prompt}</pre></> : <div className="empty-line">Preparing local prompt…</div>}</div></div>
    <div className="panel form-panel"><div className="section-title"><div><h2>Structured motion plan</h2><p>Qwen prepares editable instructions for the local cutout renderer.</p></div></div>
      <div className="action-row"><button className="button secondary" onClick={generateMotion} disabled={motionBusy}><WandSparkles size={16}/>{motionBusy ? 'Working…' : 'Generate plan with local Qwen'}</button>
      {motion?.plan && <button className="button secondary" onClick={saveMotion} disabled={motionBusy || motion.stale}><Save size={16}/> Save edited plan</button>}</div>
      <small className="muted">Uses installed qwen2.5:1.5b locally. Check every action and expression: the model can invent details, and timings are initially divided evenly.</small>
      {motion?.draft && <p className="warning-text">This is an unsaved suggestion. Review it, then choose Save edited plan.</p>}
      {motion?.stale && <p className="warning-text">The storyboard shot changed since this plan was saved. Generate a new plan before editing it.</p>}
      {editedMotion?.characters?.map((track, trackIndex) => <div className="motion-track" key={track.character_id}><strong>{track.character_id === 'monu_v1' ? 'Monu' : track.character_id} · placement</strong>
        <div className="form-grid three"><label>Facing<select value={track.facing} disabled={motion?.stale} onChange={e => changeTrack(trackIndex, 'facing', e.target.value)}><option value="front">Front</option><option value="left">Left</option><option value="right">Right</option></select></label>
        <label>Position X<input type="number" min="0" max="1" step="0.05" disabled={motion?.stale} value={track.position.x} onChange={e => changeTrack(trackIndex, 'x', e.target.value)}/></label>
        <label>Ground Y<input type="number" min="0" max="1" step="0.05" disabled={motion?.stale} value={track.position.y} onChange={e => changeTrack(trackIndex, 'y', e.target.value)}/></label></div>
        <strong>Actions</strong>
        {track.actions?.map((action, actionIndex) => <div className="form-grid" key={actionIndex}>
          <label>Action<select disabled={motion?.stale} value={action.animation} onChange={e => changeAction(trackIndex, actionIndex, 'animation', e.target.value)}>{(capabilities?.supported_actions || []).map(name => <option key={name} value={name}>{name.replaceAll('_', ' ')}</option>)}</select></label>
          <label>Start (seconds)<input disabled={motion?.stale} type="number" min="0" max={editedMotion.duration_seconds} step="0.1" value={action.start} onChange={e => changeAction(trackIndex, actionIndex, 'start', e.target.value)}/></label>
          <label>End (seconds)<input disabled={motion?.stale} type="number" min="0" max={editedMotion.duration_seconds} step="0.1" value={action.end} onChange={e => changeAction(trackIndex, actionIndex, 'end', e.target.value)}/></label>
          {action.animation === 'walk' && <label>Travel across frame (−1 to 1)<input disabled={motion?.stale} type="number" min="-1" max="1" step="0.05" value={action.travel_x} onChange={e => changeAction(trackIndex, actionIndex, 'travel_x', e.target.value)}/></label>}
          <button className="button secondary" disabled={motion?.stale || track.actions.length <= 1} onClick={() => removeAction(trackIndex, actionIndex)}>Remove action</button>
        </div>)}
        <div className="action-row"><button className="button secondary" disabled={motion?.stale || (track.actions?.at(-1)?.end ?? 0) >= editedMotion.duration_seconds} onClick={() => addAction(trackIndex)}><Plus size={15}/> Add action</button></div>
        <small className="muted">To add an action, first leave time at the end of the shot.</small>
        <strong>Facial expressions</strong>
        {track.emotions?.some(emotion => emotion.time >= editedMotion.duration_seconds) && <small className="warning-text">An expression starts at the end of the shot and will not be visible. Set its time earlier.</small>}
        {track.emotions?.map((emotion, index) => <div className="form-grid" key={index}>
          <label>Expression<select disabled={motion?.stale} value={emotion.expression} onChange={e => editExpression(trackIndex, index, 'expression', e.target.value)}>{(capabilities?.supported_expressions || []).map(name => <option key={name} value={name}>{name}</option>)}</select></label>
          <label>At (seconds)<input disabled={motion?.stale} type="number" min="0" max={editedMotion.duration_seconds} step="0.1" value={emotion.time} onChange={e => editExpression(trackIndex, index, 'time', e.target.value)}/></label>
        </div>)}
      </div>)}
      {editedMotion?.camera && <label>Camera movement<select value={editedMotion.camera.movement} disabled={motion?.stale} onChange={e => changeCamera(e.target.value)}><option value="locked">Locked</option><option value="side_tracking">Side tracking</option><option value="dolly_in">Dolly in</option><option value="dolly_out">Dolly out</option></select></label>}
      {editedMotion?.environmental_motion?.length > 0 && <div><p className="muted">This plan requests moving scenery. Choose separate approved layers above, or use a still background.</p><button className="button secondary" onClick={clearEnvironmentMotion}>Use a still background</button></div>}
      {editedMotion && <div><strong>Hand-held props</strong>{editedMotion.object_interactions?.map((item, index) => <div className="setting-row" key={index}><small>{item.prop} · {item.action} · {item.start}–{item.end}s</small><button className="text-button" onClick={() => removeInteraction(index)}>Remove</button></div>)}
        {project.id === 'storybook_test' && !editedMotion.object_interactions?.some(item => item.prop === 'windmill') && <button className="button secondary" onClick={addWindmill}>Hold the windmill for this shot</button>}</div>}
      {editedMotion && <details><summary>Sparrow animation</summary><p className="muted">Choose three approved transparent PNGs on matching canvases. Position values range from 0 to 1 across the shot. Adjust wing joints in the advanced plan if needed.</p>
        <div className="form-grid"><label>Body layer<select value={birdBody} onChange={e => setBirdBody(e.target.value)}><option value="">Select body</option>{approvedSprites.map(asset => <option key={asset.id} value={asset.id}>{asset.name}</option>)}</select></label>
        <label>Left wing layer<select value={birdLeftWing} onChange={e => setBirdLeftWing(e.target.value)}><option value="">Select left wing</option>{approvedSprites.map(asset => <option key={asset.id} value={asset.id}>{asset.name}</option>)}</select></label>
        <label>Right wing layer<select value={birdRightWing} onChange={e => setBirdRightWing(e.target.value)}><option value="">Select right wing</option>{approvedSprites.map(asset => <option key={asset.id} value={asset.id}>{asset.name}</option>)}</select></label>
        <label>Movement<select value={birdMovement} onChange={e => setBirdMovement(e.target.value)}><option value="idle">Rest</option><option value="fly">Fly</option><option value="drink_then_fly">Drink, then fly</option></select></label>
        <label>Start X<input type="number" min="0" max="1" step="0.05" value={birdX} onChange={e => setBirdX(e.target.value)}/></label><label>Start Y<input type="number" min="0" max="1" step="0.05" value={birdY} onChange={e => setBirdY(e.target.value)}/></label>
        {birdMovement !== 'idle' && <><label>Destination X<input type="number" min="0" max="1" step="0.05" value={birdEndX} onChange={e => setBirdEndX(e.target.value)}/></label><label>Destination Y<input type="number" min="0" max="1" step="0.05" value={birdEndY} onChange={e => setBirdEndY(e.target.value)}/></label></>}</div>
        <div className="action-row"><button className="button secondary" disabled={motion?.stale || !birdBody || !birdLeftWing || !birdRightWing || new Set([birdBody, birdLeftWing, birdRightWing]).size !== 3} onClick={setSparrow}>{editedMotion.actors?.length ? 'Replace sparrow plan' : 'Add sparrow to plan'}</button>{editedMotion.actors?.length > 0 && <button className="button secondary" onClick={removeSparrow}>Remove sparrow</button>}</div>
        {editedMotion.actors?.length > 0 && <small className="muted">Sparrow added. Save the motion plan before rendering.</small>}
      </details>}
      {editedMotion?.dialogue && <details><summary>Dialogue mouth timing</summary><p className="muted">Assign a dialogue recording in Timeline and include a mouth_speaking rig layer. By default the mouth follows approximate audio loudness. Add manual open-mouth intervals to override that estimate.</p>
        {(editedMotion.mouth_cues || []).map((cue, index) => <div className="form-grid" key={index}><label>Open at (seconds)<input type="number" min="0" max={editedMotion.duration_seconds} step="0.05" value={cue.start} onChange={e => editMouthCue(index, 'start', e.target.value)}/></label><label>Close at (seconds)<input type="number" min="0" max={editedMotion.duration_seconds} step="0.05" value={cue.end} onChange={e => editMouthCue(index, 'end', e.target.value)}/></label><button className="button secondary" onClick={() => removeMouthCue(index)}>Remove mouth interval</button></div>)}
        <button className="button secondary" disabled={motion?.stale || ((editedMotion.mouth_cues || []).at(-1)?.end ?? 0) + 0.2 > editedMotion.duration_seconds} onClick={addMouthCue}><Plus size={15}/> Add open-mouth interval</button>
      </details>}
      {motion?.plan && <details><summary>Advanced motion plan (JSON)</summary><label>Edit the complete plan<textarea rows="18" spellCheck="false" value={motionText} onChange={e => setMotionText(e.target.value)} /></label></details>}
    </div>
  </div>;
}

function HostedGenerate({ project, selectedShot, assets, health, settings, refresh, notify }) {
  const shot = project?.shots?.find(s => s.id === selectedShot) || project?.shots?.[0];
  const approved = assets.filter(a => a.purpose === 'environment' && a.approved);
  const [environment, setEnvironment] = useState(''); const [model, setModel] = useState('MiniMax-H3');
  const [resolution, setResolution] = useState('768P'); const [plan, setPlan] = useState(null);
  const [confirmation, setConfirmation] = useState(''); const [newTake, setNewTake] = useState(false); const [busy, setBusy] = useState(false);
  useEffect(() => { setPlan(null); setConfirmation(''); }, [shot?.id, shot?.revision, project?.ratio, environment, model, resolution, newTake]);
  if (!shot) return <div className="empty-screen">Select a storyboard shot first.</div>;
  const body = { environment_asset_id: environment || null, model, resolution, new_take: newTake };
  async function prepare() { setBusy(true); try { const result = await post(`/projects/${project.id}/shots/${shot.id}/dry-run`, body); setPlan(result); notify('Dry run complete. No generation request was sent.'); } catch (err) { notify(err.message, true); } finally { setBusy(false); } }
  async function generate() { setBusy(true); try { await post(`/projects/${project.id}/shots/${shot.id}/generate`, { ...body, confirmation, new_take: newTake }); await refresh(); notify('Generation submitted. Track it in Timeline.'); } catch (err) { notify(err.message, true); } finally { setBusy(false); } }
  return <div className="page-stack"><div className="page-heading"><div><h1>Generate a shot</h1><p>Review the prompt and estimate before sending anything.</p></div><span className="status warning">H3 · {health?.minimax_configured ? 'Key configured' : 'Key required'}</span></div>
    <div className="generation-grid"><div className="panel form-panel"><div className="section-title"><div><h2>{shot.title}</h2><p>{shot.duration} seconds · {project.ratio} · 24 fps</p></div><Film size={20}/></div>
      <div className="form-grid"><label>Model<select value={model} onChange={e => { setModel(e.target.value); setResolution('768P'); }}><option>MiniMax-H3</option><option>MiniMax-H3-Highspeed</option><option>MiniMax-H3-Lite</option></select></label><label>Native resolution<select value={resolution} onChange={e => setResolution(e.target.value)}><option>768P</option><option>480P</option>{model === 'MiniMax-H3' && <option>2K</option>}</select></label></div>
      <label>Approved environment<select value={environment} onChange={e => setEnvironment(e.target.value)}><option value="">Select a reviewed image</option>{approved.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}</select></label><p className="muted">The selected character and environment images are sent as references. H3 clips are silent; upload approved dialogue during export. Review identity and lip sync by eye.</p>
      <label className="check-line"><input type="checkbox" checked={newTake} onChange={e => setNewTake(e.target.checked)}/> Create a new paid take if a matching request already exists.</label><button className="button secondary" onClick={prepare} disabled={busy}><CheckCircle2 size={16}/> Run dry check</button>
      {plan && <div className="estimate"><div><span>ESTIMATED SHOT COST</span><strong>${plan.estimated_usd}</strong></div><small>{plan.pricing_note}</small><div className="reference-audit"><span>REFERENCES TO SEND</span>{plan.request.references.length ? plan.request.references.map(ref => <small key={ref.sha256}>{ref.purpose}: {ref.path.split(/[\\/]/).pop()}<br/>SHA-256: {ref.sha256}</small>) : <small>No approved references included in this dry check.</small>}</div>{plan.warnings.map(w => <p className="warning-text" key={w}>{w}</p>)}</div>}
      {plan && <><label>Type the confirmation exactly<input placeholder={plan.confirmation} value={confirmation} onChange={e => setConfirmation(e.target.value)}/></label><small className="muted">{plan.confirmation}</small><button className="button primary" onClick={generate} disabled={busy || !health?.minimax_configured || !environment || plan.warnings.length > 0 || confirmation !== plan.confirmation || Number(settings?.max_generation_usd || 0) <= 0}><Play size={16}/> Submit generation</button></>}
    </div><div className="panel prompt-panel"><div className="section-title"><div><h2>H3 prompt</h2><p>Generated from the storyboard and permanent style.</p></div></div>{plan ? <pre>{plan.request.prompt}</pre> : <div className="empty-line">Run a dry check to review the exact prompt and estimate.</div>}</div></div>
  </div>;
}

function ReviewControls({ job, review }) {
  const [identity, setIdentity] = useState(false);
  const [motion, setMotion] = useState(false);
  if (job.reviewed_sha256) return <span className="status">Reviewed</span>;
  return <div className="review-controls"><small>After watching the clip, confirm:</small><label className="check-line"><input type="checkbox" checked={identity} onChange={e => setIdentity(e.target.checked)}/> Character and style match the references</label><label className="check-line"><input type="checkbox" checked={motion} onChange={e => setMotion(e.target.checked)}/> Movement and textures look acceptable</label><button className="button secondary" disabled={!identity || !motion} onClick={() => review(job)}>Save review</button></div>;
}

export function Timeline({ project, jobs, assets, navigate, refresh, notify }) {
  const [tracks, setTracks] = useState([]);
  const [audioShot, setAudioShot] = useState('');
  const [audioAsset, setAudioAsset] = useState('');
  const [audioRole, setAudioRole] = useState('narration');
  const [audioOffset, setAudioOffset] = useState(0);
  const [audioBusy, setAudioBusy] = useState(false);
  const [voiceStatus, setVoiceStatus] = useState(null);
  const [voice, setVoice] = useState('hf_alpha');
  const [voiceSpeed, setVoiceSpeed] = useState(1);
  const shotRevisions = project?.shots?.map(shot => `${shot.id}:${shot.revision}`).join('|') || '';
  useEffect(() => { setTracks([]); setAudioShot(''); setAudioAsset(''); setAudioOffset(0); }, [project?.id]);
  useEffect(() => {
    if (!project?.id) return;
    let active = true;
    api(`/projects/${project.id}/audio-tracks`).then(value => { if (active) setTracks(value); }).catch(err => { if (active) notify(err.message, true); });
    return () => { active = false; };
  }, [project?.id, shotRevisions, notify]);
  useEffect(() => {
    let active = true;
    api('/local-voice/capabilities').then(value => { if (active) { setVoiceStatus(value); setVoice(previous => value.voices?.includes(previous) ? previous : (value.voices?.[0] || 'hf_alpha')); } }).catch(err => { if (active) notify(err.message, true); });
    return () => { active = false; };
  }, [notify]);
  if (!project) return <div className="empty-screen">Select a project to view its timeline.</div>;
  const total = project.shots.reduce((sum, s) => sum + Number(s.duration), 0);
  const targetShot = audioShot || project.shots[0]?.id || '';
  async function resume(id) { try { await post(`/jobs/${id}/resume`, {}); await refresh(); notify('Polling resumed using the saved task ID.'); } catch (err) { notify(err.message, true); } }
  async function localControl(id, action) { try { await post(`/local-render-jobs/${id}/${action}`, {}); await refresh(); notify(({ cancel: 'Cancellation requested.', retry: 'Local render queued again.', pause: 'Pause requested.', resume: 'Local render resumed.' })[action]); } catch (err) { notify(err.message, true); } }
  async function select(job) { try { await post(`/projects/${project.id}/shots/${job.shot_id}/select-take`, { job_id: job.id }); await refresh(); notify('Take selected for export.'); } catch (err) { notify(err.message, true); } }
  async function review(job) { try { await post(`/jobs/${job.id}/review`, { identity_checked: true, motion_checked: true }); await refresh(); notify('Review saved for this exact clip.'); } catch (err) { notify(err.message, true); } }
  async function uploadRecording(event) {
    const file = event.target.files?.[0]; event.target.value = '';
    if (!file) return;
    const form = new FormData(); form.append('file', file); form.append('purpose', 'dialogue');
    setAudioBusy(true);
    try { const asset = await api('/assets', { method: 'POST', body: form }); setAudioAsset(asset.id); await refresh(); notify('Recording uploaded. Assign it to a shot below.'); }
    catch (err) { notify(err.message, true); } finally { setAudioBusy(false); }
  }
  async function assignAudio() {
    setAudioBusy(true);
    try {
      const result = await post(`/projects/${project.id}/shots/${targetShot}/audio-tracks`, { asset_id: audioAsset, role: audioRole, start_offset: Number(audioOffset) });
      setTracks(result); notify('Recording assigned to this shot.');
    } catch (err) { notify(err.message, true); } finally { setAudioBusy(false); }
  }
  async function generateVoice() {
    setAudioBusy(true);
    try {
      const result = await post(`/projects/${project.id}/shots/${targetShot}/local-voice`, { role: audioRole, voice, speed: Number(voiceSpeed) });
      setTracks(result.tracks); setAudioAsset(result.asset.id); await refresh();
      notify(result.attached ? 'Local voice generated and assigned. Listen to it before export.' : result.warning, !result.attached);
    } catch (err) { notify(err.message, true); } finally { setAudioBusy(false); }
  }
  async function removeAudio(track) {
    setAudioBusy(true);
    try { setTracks(await post(`/projects/${project.id}/audio-tracks/${track.id}/remove`, {})); notify('Recording removed from the shot; the original file is still in your library.'); }
    catch (err) { notify(err.message, true); } finally { setAudioBusy(false); }
  }
  return <div className="page-stack"><div className="page-heading"><div><h1>Timeline</h1><p>{project.title} · {displayTime(total)} · {project.fps || 24} fps</p></div><button className="button secondary" onClick={refresh}><RefreshCw size={16}/> Refresh jobs</button></div>
    <div className="panel form-panel"><div className="section-title"><div><h2>Shot sequence</h2><p>Completed takes are selected automatically for export.</p></div></div><div className="timeline-ruler"><span>00:00</span><span>{displayTime(total)}</span></div><div className="timeline-track">{project.shots.map(s => <button key={s.id} style={{ flex: Number(s.duration) }} onClick={() => navigate('Storyboard')}><Film size={16}/><span>{s.title}</span><small>{s.duration}s</small></button>)}</div></div>
    <div className="panel form-panel"><div className="section-title"><div><h2>Shot audio</h2><p>Upload your own recording and place it within a shot. Original files remain unchanged.</p></div></div>
      <label className="button secondary upload-button"><Plus size={16}/> Upload WAV or MP3<input type="file" accept="audio/wav,audio/mpeg" disabled={audioBusy} onChange={uploadRecording}/></label>
      <div className="form-grid"><label>Shot<select value={targetShot} onChange={e => setAudioShot(e.target.value)}>{project.shots.map(shot => <option key={shot.id} value={shot.id}>{shot.title} · {shot.duration}s</option>)}</select></label>
      <label>Recording<select value={audioAsset} onChange={e => setAudioAsset(e.target.value)}><option value="">Select an uploaded recording</option>{assets.filter(a => a.purpose === 'dialogue').map(asset => <option key={asset.id} value={asset.id}>{asset.name} · {asset.metadata?.duration_seconds?.toFixed(1)}s</option>)}</select></label>
      <label>Track type<select value={audioRole} onChange={e => setAudioRole(e.target.value)}><option value="narration">Narration</option><option value="dialogue">Dialogue</option><option value="effect">Sound effect</option><option value="music">Music</option></select></label>
      <label>Start within shot (seconds)<input type="number" min="0" max="15" step="0.1" value={audioOffset} onChange={e => setAudioOffset(e.target.value)}/></label></div>
      <button className="button secondary" onClick={assignAudio} disabled={audioBusy || !targetShot || !audioAsset}>Assign recording</button>
      {voiceStatus?.installed ? <div className="form-grid"><label>Local Hindi voice<select value={voice} onChange={e => setVoice(e.target.value)}>{voiceStatus.voices.map(id => <option value={id} key={id}>{id === 'hf_alpha' ? 'Hindi voice · Alpha' : 'Hindi voice · Omega'}</option>)}</select></label>
        <label>Speaking speed<input type="number" min="0.7" max="1.3" step="0.05" value={voiceSpeed} onChange={e => setVoiceSpeed(e.target.value)}/></label>
        <button className="button secondary" disabled={audioBusy || !targetShot || !['narration', 'dialogue'].includes(audioRole)} onClick={generateVoice}>Generate {audioRole} locally</button>
        <small className="muted">Uses the text saved in the selected storyboard shot. Listen and review pronunciation.</small></div>
        : <small className="muted">Local Hindi voice is not installed. You can upload your own recording.</small>}
      <small className="muted">One recording per type can be assigned per shot. Reassigning a type replaces that shot's assignment, not the uploaded file. Use audio you have permission to include. The app checks the actual duration.</small>
      {tracks.map(track => <div className="setting-row" key={track.id}><div><strong>{project.shots.find(shot => shot.id === track.shot_id)?.title} · {track.role}</strong><small>{track.name} · starts at {track.start_offset}s · {track.duration.toFixed(1)}s{track.stale ? ' · shot changed; assign again' : ''}</small><audio controls preload="none" src={`/api/assets/${track.asset_id}/file`}/></div><button className="text-button" disabled={audioBusy} onClick={() => removeAudio(track)}>Remove from shot</button></div>)}
    </div>
    <div className="panel projects-panel"><div className="section-title"><div><h2>Generation jobs</h2><p>Local jobs are saved across restarts. Watch and review each selected take before export.</p></div></div>{jobs.length ? jobs.map(job => <div className="job-row" key={job.id}><div><strong>{job.state.replaceAll('_', ' ')}</strong><small>Shot {job.shot_id} · {job.request?.provider === 'local_godot' ? 'local Godot render' : job.request?.provider === 'local_import' ? 'imported local clip' : `estimate $${(job.estimated_cents / 100).toFixed(2)}`}</small>{job.request?.provider === 'local_godot' && job.usage?.total_frames && <small>{job.usage.frame}/{job.usage.total_frames} frames {job.usage.stage ? `· ${job.usage.stage}` : ''}</small>}{job.error && <small className="warning-text">{job.error}</small>}</div><div className="action-row">{job.state === 'completed' && <><a className="text-button" href={`/api/jobs/${job.id}/video`} target="_blank" rel="noreferrer">View clip</a><button className="button secondary" onClick={() => select(job)}>Select take</button><ReviewControls job={job} review={review}/></>}{job.request?.provider === 'local_godot' && ['queued','processing','validating'].includes(job.state) && <button className="button secondary" onClick={() => localControl(job.id, 'pause')}>Pause</button>}{job.request?.provider === 'local_godot' && ['paused_queued','pausing','paused'].includes(job.state) && <button className="button secondary" onClick={() => localControl(job.id, 'resume')}>Resume</button>}{job.request?.provider === 'local_godot' && ['queued','paused_queued','processing','validating','pausing','paused'].includes(job.state) && <button className="button secondary" onClick={() => localControl(job.id, 'cancel')}>Cancel</button>}{job.request?.provider === 'local_godot' && ['failed','cancelled'].includes(job.state) && <button className="button secondary" onClick={() => localControl(job.id, 'retry')}>Retry</button>}{job.remote_task_id && ['submitted','processing','downloading','validating'].includes(job.state) && <button className="button secondary" onClick={() => resume(job.id)}>Resume</button>}</div></div>) : <div className="empty-line">No generation jobs yet. A dry run does not create a paid job.</div>}</div>
  </div>;
}

export function Export({ project, assets, jobs, notify, refresh }) {
  const [dialogue, setDialogue] = useState(''); const [result, setResult] = useState(null); const [busy, setBusy] = useState(false);
  useEffect(() => { setDialogue(''); setResult(null); }, [project?.id]);
  if (!project) return <div className="empty-screen">Select a project to export.</div>;
  const ready = project.shots.length > 0 && project.shots.every(s => s.selected_job_id && jobs.some(job => job.id === s.selected_job_id && job.reviewed_sha256));
  async function exportVideo() { setBusy(true); try { const out = await post(`/projects/${project.id}/export`, { ratio: project.ratio, dialogue_asset_id: dialogue && dialogue !== 'shot_tracks' ? dialogue : null, use_shot_tracks: dialogue === 'shot_tracks' }); setResult(out); notify('Export complete.'); } catch (err) { notify(err.message, true); } finally { setBusy(false); } }
  async function uploadDialogue(event) { const file = event.target.files?.[0]; event.target.value = ''; if (!file) return; const form = new FormData(); form.append('file', file); form.append('purpose', 'dialogue'); setBusy(true); try { const asset = await api('/assets', { method: 'POST', body: form }); setDialogue(asset.id); await refresh(); notify('Dialogue uploaded.'); } catch (err) { notify(err.message, true); } finally { setBusy(false); } }
  return <div className="page-stack narrow"><div className="page-heading"><div><h1>Export studio</h1><p>Prepare an MP4 from completed shots.</p></div></div><div className="panel form-panel"><div className="section-title"><div><h2>Delivery settings</h2><p>{project.ratio === '9:16' ? 'Portrait · 1080 × 1920' : 'Landscape · 1920 × 1080'}</p></div></div><div className="setting-row"><div><strong>Frame rate</strong><small>Project frame rate</small></div><span>{project.fps || 24} fps</span></div><div className="setting-row"><div><strong>Video codec</strong><small>MP4 · yuv420p</small></div><span>H.264</span></div><label>Audio<select value={dialogue} onChange={e => setDialogue(e.target.value)}><option value="">No dialogue track</option><option value="shot_tracks">Recordings assigned in Timeline</option>{assets.filter(a => a.purpose === 'dialogue').map(a => <option key={a.id} value={a.id}>{a.name} · whole video</option>)}</select></label><label className="button secondary upload-button"><Plus size={16}/> Upload dialogue<input type="file" accept="audio/wav,audio/mpeg" onChange={uploadDialogue} disabled={busy}/></label><a className="text-button" href={`/api/projects/${project.id}/subtitles.srt`} download>Download editable subtitles <Download size={15}/></a><small className="muted">Subtitle cues use recording boundaries when assigned; review them against speech. They are not word aligned.</small><p className="muted">The export size is a delivery canvas; it does not increase the model's native detail. Compose portrait shots in a separate 9:16 project.</p><button className="button primary" disabled={!ready || busy} onClick={exportVideo}><Download size={16}/> {busy ? 'Exporting…' : 'Export MP4'}</button>{!ready && <p className="warning-text">Select and review a completed clip for every shot in Timeline first.</p>}{result && <a className="text-button" href={result.url} download>Download completed export <Download size={15}/></a>}</div></div>;
}
