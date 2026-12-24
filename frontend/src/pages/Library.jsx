import React, { useEffect, useState } from 'react';
import { Check, Plus, Upload, UserRound, Image as ImageIcon, LockKeyhole, Sparkles } from 'lucide-react';
import { api, post, put } from '../api';

export function Characters({ characters, assets, refresh, notify }) {
  const [selected, setSelected] = useState('monu_v1');
  const [uploading, setUploading] = useState(false);
  const character = characters.find(c => c.id === selected) || characters[0];
  const reference = assets.find(a => a.id === character?.asset_id);
  const environments = assets.filter(a => a.purpose === 'environment');
  const sprites = assets.filter(a => a.purpose === 'sprite');
  const [description, setDescription] = useState('');
  const [personality, setPersonality] = useState('');
  const [rigs, setRigs] = useState([]);
  useEffect(() => { setDescription(character?.description || ''); setPersonality(character?.personality || ''); }, [character?.id, character?.description, character?.personality]);
  useEffect(() => {
    if (selected !== 'monu_v1') { setRigs([]); return; }
    let active = true;
    api('/characters/monu_v1/rigs').then(value => { if (active) setRigs(value); }).catch(err => { if (active) notify(err.message, true); });
    return () => { active = false; };
  }, [selected, character?.approved_sha256, notify]);

  async function upload(event, purpose) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    const form = new FormData(); form.append('file', file); form.append('purpose', purpose);
    setUploading(true);
    try {
      const asset = await api('/assets', { method: 'POST', body: form });
      if (purpose === 'character') await post(`/characters/${selected}/reference`, { asset_id: asset.id });
      await refresh(); notify(`${purpose === 'character' ? 'Character' : purpose === 'sprite' ? 'Supporting artwork' : 'Environment'} added for review.`);
    } catch (err) { notify(err.message, true); } finally { setUploading(false); }
  }
  async function approveCharacter() {
    if (!reference) return;
    try { await post(`/characters/${selected}/approve`, { sha256: reference.sha256 }); await refresh(); notify(`${character.name}'s reference was approved.`); }
    catch (err) { notify(err.message, true); }
  }
  async function approveEnvironment(asset) {
    try { await post(`/assets/${asset.id}/approve`, { sha256: asset.sha256 }); await refresh(); notify('Environment reference approved.'); }
    catch (err) { notify(err.message, true); }
  }
  async function approveSprite(asset) {
    try { await post(`/assets/${asset.id}/approve`, { sha256: asset.sha256 }); await refresh(); notify('Supporting artwork approved.'); }
    catch (err) { notify(err.message, true); }
  }
  async function saveCharacter() {
    try { await put(`/characters/${selected}`, {description, personality}); await refresh(); notify('Character notes saved. Please review the reference again.'); }
    catch (err) { notify(err.message, true); }
  }
  async function uploadRig(event) {
    const file = event.target.files?.[0]; event.target.value = '';
    if (!file) return;
    const form = new FormData(); form.append('file', file);
    setUploading(true);
    try {
      await api('/characters/monu_v1/rigs', { method: 'POST', body: form });
      setRigs(await api('/characters/monu_v1/rigs'));
      notify('Rig imported. Review its preview and layers before approving.');
    } catch (err) { notify(err.message, true); } finally { setUploading(false); }
  }
  async function approveRig(rig) {
    try {
      await post(`/rigs/${rig.id}/approve`, { sha256: rig.sha256 });
      setRigs(await api('/characters/monu_v1/rigs'));
      notify('The reviewed rig was approved for this character sheet.');
    } catch (err) { notify(err.message, true); }
  }

  return <div className="page-stack">
    <div className="page-heading"><div><h1>Character studio</h1><p>Keep one reviewed identity across the series.</p></div><span className="small-tag">STORYBOOK UNIVERSE</span></div>
    <div className="character-layout">
      <div className="character-list panel"><div className="section-title">Characters <span>{characters.length}</span></div>
        {characters.map(c => <button key={c.id} className={`character-row ${selected === c.id ? 'selected' : ''}`} onClick={() => setSelected(c.id)}>
          <span className="round-icon"><UserRound size={17} /></span><span><strong>{c.name}</strong><small>{c.id}</small></span><span className={`tiny-state ${c.approved_sha256 ? 'good' : ''}`}>{c.approved_sha256 ? 'Approved' : 'Draft'}</span>
        </button>)}
      </div>
      <div className="panel character-detail">
        <div className="section-title"><div><h2>{character?.name || 'Character'}</h2><p>{character?.id}</p></div><span className={`status ${character?.approved_sha256 ? 'success' : 'warning'}`}>{character?.approved_sha256 ? 'Approved' : 'Awaiting review'}</span></div>
        <div className="reference-layout"><div className="reference-frame">{reference ? <img src={`/api/assets/${reference.id}/file`} alt={`${character.name} reference`} /> : <div className="empty-media"><ImageIcon size={30} /><strong>No reference selected</strong><span>Upload a character image to review it here.</span></div>}</div>
          <div className="reference-info">{selected === 'monu_v1' ? <><div className="eyebrow-label">CHARACTER NOTES</div><p>{character?.description}</p><div className="eyebrow-label">PERSONALITY</div><p>{character?.personality}</p></> : <><label className="full-width">Character notes<textarea rows="4" value={description} onChange={e => setDescription(e.target.value)}/></label><label className="full-width">Personality<textarea rows="2" value={personality} onChange={e => setPersonality(e.target.value)}/></label><button className="button secondary" onClick={saveCharacter} disabled={!description.trim()}>Save character notes</button></>}
            <label className="button secondary upload-button"><Upload size={16} /> {uploading ? 'Uploading…' : 'Upload reference'}<input type="file" accept="image/png,image/jpeg,image/webp,image/gif" onChange={e => upload(e, 'character')} disabled={uploading} /></label>
            <button className="button primary" onClick={approveCharacter} disabled={!reference || !!character?.approved_sha256}><Check size={16} /> {character?.approved_sha256 ? 'Reference approved' : 'Approve this reference'}</button>
            <small className="muted">Approval applies only to this exact file. Replacing it requires a new review.</small>
          </div></div>
      </div>
    </div>
    {selected === 'monu_v1' && <div className="panel environment-panel"><div className="section-title"><div><h2>Layered animation rigs</h2><p>Import artwork prepared from Monu's approved sheet, then review every layer.</p></div>
      <label className="button secondary upload-button"><Upload size={16}/> Import rig ZIP<input type="file" accept=".zip,application/zip" onChange={uploadRig} disabled={uploading || !character?.approved_sha256}/></label></div>
      <p className="muted">A rig is separate PNG body and face layers with joint positions. One rig covers one facing direction. <a href="/api/local-animation/rig-format" target="_blank" rel="noreferrer">Read the rig format</a>.</p>
      {!character?.approved_sha256 && <p className="warning-text">Approve the revised Monu sheet before importing a rig.</p>}
      {rigs.map(rig => { const matches = rig.reference_sha256 === character?.approved_sha256; const accepted = matches && rig.approved_sha256 === rig.sha256;
        return <div className="rig-review" key={rig.id}><div className="rig-summary">
          <img src={`/api/rigs/${rig.id}/preview`} alt={`${rig.name} assembled neutral pose`} />
          <div><strong>{rig.name}</strong><small>{rig.manifest.facing} facing · {Object.keys(rig.manifest.layers).length} layers</small><small>{accepted ? 'Approved for current sheet' : matches ? 'Awaiting rig review' : 'Sheet changed; import a matching rig'}</small>
          <button className="button secondary" disabled={!matches || accepted || uploading} onClick={() => approveRig(rig)}><Check size={15}/> {accepted ? 'Rig approved' : 'Approve these rig layers'}</button></div></div>
          <details><summary>Inspect all rig layers</summary><div className="rig-layer-grid">{Object.keys(rig.manifest.layers).map(name => <figure key={name}>
            <img loading="lazy" src={`/api/rigs/${rig.id}/layers/${name}`} alt={name.replaceAll('_', ' ')}/><figcaption>{name.replaceAll('_', ' ')}</figcaption>
          </figure>)}</div></details>
        </div>;
      })}
    </div>}
    <div className="panel environment-panel"><div className="section-title"><div><h2>Environment references</h2><p>Review a painted location before using it in a shot.</p></div><label className="button secondary upload-button"><Plus size={16} /> Add environment<input type="file" accept="image/png,image/jpeg,image/webp,image/gif" onChange={e => upload(e, 'environment')} disabled={uploading} /></label></div>
      {environments.length ? <div className="asset-grid">{environments.map(asset => <div className="asset-item" key={asset.id}><img src={`/api/assets/${asset.id}/file`} alt={asset.name}/><div><strong>{asset.name}</strong><span className={`tiny-state ${asset.approved ? 'good' : ''}`}>{asset.approved ? 'Approved' : 'Needs review'}</span></div><button className="text-button" disabled={!!asset.approved} onClick={() => approveEnvironment(asset)}>{asset.approved ? 'Approved' : 'Approve reference'}</button></div>)}</div> : <div className="empty-line">No environment reference has been uploaded yet.</div>}
    </div>
    <div className="panel environment-panel"><div className="section-title"><div><h2>Supporting animation artwork</h2><p>For the sparrow, provide transparent body, left-wing and right-wing PNGs on matching canvases.</p></div><label className="button secondary upload-button"><Plus size={16}/> Add PNG layer<input type="file" accept="image/png" onChange={e => upload(e, 'sprite')} disabled={uploading}/></label></div>
      {sprites.length ? <div className="asset-grid">{sprites.map(asset => <div className="asset-item rig-sprite" key={asset.id}><img src={`/api/assets/${asset.id}/file`} alt={asset.name}/><div><strong>{asset.name}</strong><span className={`tiny-state ${asset.approved ? 'good' : ''}`}>{asset.approved ? 'Approved' : 'Needs review'}</span></div><button className="text-button" disabled={!!asset.approved} onClick={() => approveSprite(asset)}>{asset.approved ? 'Approved' : 'Approve layer'}</button></div>)}</div> : <div className="empty-line">No supporting animation layers have been uploaded.</div>}
    </div>
  </div>;
}

export function Story({ onCreated, health, notify }) {
  const [form, setForm] = useState({ title: '', idea: '', genre: 'Adventure', language: 'Hindi', audience: 'Family', duration: 30, ratio: '16:9', fps: 24, confirm_text_submission: false });
  const [localModel, setLocalModel] = useState('qwen2.5:1.5b');
  const [busy, setBusy] = useState(false);
  const field = key => ({ value: form[key], onChange: e => setForm({ ...form, [key]: e.target.value }) });
  async function create(provider) {
    setBusy(true);
    try {
      const data = { ...form, duration: Number(form.duration) };
      const path = provider === 'gemini' ? '/stories/generate' : provider === 'ollama' ? '/stories/generate-local' : '/projects';
      const project = await post(path, provider === 'ollama' ? { ...data, local_model: localModel } : data);
      onCreated(project); notify(provider === 'ollama' ? 'Local Ollama screenplay saved.' : provider === 'gemini' ? 'Gemini screenplay saved.' : 'Draft project created.');
    } catch (err) { notify(err.message, true); } finally { setBusy(false); }
  }
  return <div className="page-stack narrow"><div className="page-heading"><div><h1>Story studio</h1><p>Start an episode with a premise, then shape its shots.</p></div></div>
    <div className="panel form-panel"><div className="section-title"><div><h2>New story</h2><p>All projects use the Monu Storybook Universe.</p></div></div>
      <div className="form-grid"><label>Story title<input placeholder="Give your story a title" {...field('title')} /></label><label>Genre<select {...field('genre')}>{['Comedy','Adventure','Mystery','Emotional','Friendship','Fantasy','Family'].map(x => <option key={x}>{x}</option>)}</select></label></div>
      <label>Story idea<textarea rows="5" placeholder="What happens in this episode?" {...field('idea')} /></label>
      <div className="form-grid three"><label>Target duration <span className="muted">seconds</span><input type="number" min="4" max="900" {...field('duration')} /></label><label>Language<input {...field('language')} /></label><label>Canvas<select {...field('ratio')}><option>16:9</option><option>9:16</option></select></label></div>
      <label>Frame rate<select value={form.fps} onChange={e => setForm({ ...form, fps: Number(e.target.value) })}><option value={24}>24 fps</option><option value={30}>30 fps</option></select></label>
      <label>Local Ollama model<select value={localModel} onChange={e => setLocalModel(e.target.value)}><option value="qwen2.5:1.5b">Qwen 2.5 · 1.5B · Apache 2.0</option><option value="qwen2.5:3b">Qwen 2.5 · 3B · research</option><option value="qwen2.5:7b">Qwen 2.5 · 7B · Apache 2.0</option><option value="llama3.2:3b">Llama 3.2 · 3B</option><option value="llama3.2:1b">Llama 3.2 · 1B</option></select></label>
      {localModel === 'qwen2.5:3b' && <p className="warning-text">Qwen 2.5 3B is licensed for research and evaluation. Commercial use requires a separate license. <a href="https://ollama.com/library/qwen2.5:3b/blobs/b5c0e5cf74cf" target="_blank" rel="noreferrer">Read the license</a>.</p>}
      <div className="action-row"><button className="button primary" disabled={busy || !form.title.trim() || !form.idea.trim()} onClick={() => create('draft')}><Plus size={16}/> Create local draft</button><button className="button secondary" disabled={busy || !form.title.trim() || !form.idea.trim() || Number(form.duration) < 4 || Number(form.duration) > 120} onClick={() => create('ollama')}><Sparkles size={16}/> Generate with local Ollama</button></div>
      <small className="muted">Ollama must be running with the selected model already installed. The studio never downloads models. Local generation supports 4–120 seconds at a time; review and edit the Hindi dialogue.</small>
      <label className="check-line"><input type="checkbox" checked={form.confirm_text_submission} onChange={e => setForm({ ...form, confirm_text_submission: e.target.checked })} /> I understand the story brief will be sent to Gemini and may incur provider charges.</label>
      <button className="button secondary" disabled={busy || !health?.gemini_configured || !form.confirm_text_submission || !form.title.trim() || !form.idea.trim()} onClick={() => create('gemini')}><Sparkles size={16}/> Generate with Gemini</button>
      <small className="muted">A local draft is an editable shot outline. Gemini requires an API key and your confirmation.</small>
    </div>
  </div>;
}

export function Settings({ settings, health, refresh, notify }) {
  const [budget, setBudget] = useState('0');
  useEffect(() => { if (settings) setBudget(String(settings.max_generation_usd)); }, [settings]);
  async function save() { try { await put('/settings', { max_generation_usd: Number(budget) }); await refresh(); notify('Project budget limit saved.'); } catch (err) { notify(err.message, true); } }
  return <div className="page-stack narrow"><div className="page-heading"><div><h1>Settings</h1><p>Manage provider readiness and spending limits.</p></div></div>
    <div className="panel form-panel"><div className="section-title"><div><h2>Provider connections</h2><p>Credentials stay on your computer.</p></div><LockKeyhole size={19} className="muted"/></div>
      <div className="setting-row"><div><strong>MiniMax-H3</strong><small>{settings?.api_base || 'https://api.minimax.io'}</small></div><span className={`status ${health?.minimax_configured ? 'success' : 'warning'}`}>{health?.minimax_configured ? 'Key configured' : 'Key not configured'}</span></div>
      <div className="setting-row"><div><strong>Gemini</strong><small>Optional hosted screenplay generation</small></div><span className={`status ${health?.gemini_configured ? 'success' : 'warning'}`}>{health?.gemini_configured ? 'Key configured' : 'Key not configured'}</span></div><div className="setting-row"><div><strong>Ollama</strong><small>Local Qwen or Llama for screenplay generation</small></div><span className="status">No API key</span></div>
      <p className="help-text">Set <code>MINIMAX_API_KEY</code> and <code>GEMINI_API_KEY</code> in the local <code>.env</code> file, then restart the server. Keys are never shown here.</p>
      <label>Maximum spend per project (USD)<input type="number" min="0" step="0.01" value={budget} onChange={e => setBudget(e.target.value)}/></label><button className="button primary" onClick={save}>Save limit</button><p className="muted">Each H3 shot also requires its own exact confirmation. Estimates use published rates and may differ from the provider bill.</p>
    </div>
  </div>;
}

export function Continuity({ notify }) {
  const [notes, setNotes] = useState([]);
  const [category, setCategory] = useState('character');
  const [entry, setEntry] = useState('');
  useEffect(() => { api('/series/monu/continuity').then(setNotes).catch(err => notify(err.message, true)); }, [notify]);
  async function add() {
    try { const updated = await post('/series/monu/continuity', { category, entry }); setNotes(updated); setEntry(''); notify('Series note saved.'); }
    catch (err) { notify(err.message, true); }
  }
  return <div className="page-stack narrow"><div className="page-heading"><div><h1>Series continuity</h1><p>Keep approved facts consistent across Monu's episodes.</p></div></div>
    <div className="panel form-panel"><div className="section-title"><div><h2>Add a series note</h2><p>These notes are included when you explicitly request a Gemini screenplay.</p></div></div>
      <label>Category<select value={category} onChange={e => setCategory(e.target.value)}>{['character','relationship','location','event','unresolved'].map(x => <option key={x}>{x}</option>)}</select></label>
      <label>Note<textarea rows="3" value={entry} onChange={e => setEntry(e.target.value)} placeholder="For example, Monu keeps the windmill in his room." /></label>
      <button className="button primary" onClick={add} disabled={!entry.trim()}>Save note</button>
    </div><div className="panel projects-panel"><div className="section-title"><div><h2>Series notes</h2><p>Shared across episodes in this studio.</p></div></div>{notes.length ? notes.map(n => <div className="job-row" key={n.id}><div><strong>{n.category}</strong><small>{n.entry}</small></div></div>) : <div className="empty-line">No continuity notes yet.</div>}</div></div>;
}
