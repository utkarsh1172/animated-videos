import React, { useCallback, useEffect, useState } from 'react';
import { BookOpen, Clapperboard, Film, Home, Layers3, Menu, Play, Settings as SettingsIcon, SlidersHorizontal, Upload, UsersRound, X } from 'lucide-react';
import { api } from './api';
import { Characters, Continuity, Settings, Story } from './pages/Library';
import { Dashboard, Export, Generate, Storyboard, Timeline } from './pages/Workspace';

const navigation = [
  ['Dashboard', Home], ['Characters', UsersRound], ['Story', BookOpen], ['Storyboard', Film],
  ['Generate', Play], ['Timeline', Layers3], ['Continuity', BookOpen], ['Export', Upload], ['Settings', SettingsIcon],
];

export default function App() {
  const [page, setPage] = useState('Dashboard'); const [mobileOpen, setMobileOpen] = useState(false);
  const [projects, setProjects] = useState([]); const [projectId, setProjectId] = useState('storybook_test');
  const [project, setProject] = useState(null); const [selectedShot, setSelectedShot] = useState('');
  const [characters, setCharacters] = useState([]); const [assets, setAssets] = useState([]);
  const [health, setHealth] = useState(null); const [settings, setSettings] = useState(null); const [jobs, setJobs] = useState([]);
  const [notice, setNotice] = useState(null);

  const notify = useCallback((message, error = false) => setNotice({ message, error }), []);
  const refreshProject = useCallback(async () => {
    if (!projectId) return;
    const [nextProject, nextJobs] = await Promise.all([api(`/projects/${projectId}`), api(`/projects/${projectId}/jobs`)]);
    setProject(nextProject); setJobs(nextJobs);
    setSelectedShot(previous => nextProject.shots.some(s => s.id === previous) ? previous : nextProject.shots[0]?.id || '');
  }, [projectId]);
  const refresh = useCallback(async () => {
    try {
      const [h, p, c, a, s] = await Promise.all([api('/health'), api('/projects'), api('/characters'), api('/assets'), api('/settings')]);
      setHealth(h); setProjects(p); setCharacters(c); setAssets(a); setSettings(s);
      if (projectId) await refreshProject();
    } catch (err) { notify(err.message, true); }
  }, [projectId, refreshProject, notify]);

  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => { const timer = setInterval(() => { refreshProject().catch(() => {}); }, 12000); return () => clearInterval(timer); }, [refreshProject]);
  useEffect(() => { if (!notice) return; const timer = setTimeout(() => setNotice(null), 6000); return () => clearTimeout(timer); }, [notice]);
  function navigate(next) { setPage(next); setMobileOpen(false); }
  function onCreated(next) { setProjects(previous => [next, ...previous.filter(item => item.id !== next.id)]); setProjectId(next.id); setProject(next); setSelectedShot(next.shots?.[0]?.id || ''); setPage('Storyboard'); }

  const common = { project, selectedShot, setSelectedShot, characters, assets, health, settings, jobs, navigate, notify, refresh, refreshProject };
  const pages = {
    Dashboard: <Dashboard {...common} projects={projects} openProject={setProjectId}/>,
    Characters: <Characters characters={characters} assets={assets} refresh={refresh} notify={notify}/>,
    Story: <Story onCreated={onCreated} health={health} notify={notify}/>,
    Storyboard: <Storyboard {...common}/>, Generate: <Generate {...common}/>,
    Timeline: <Timeline {...common}/>, Continuity: <Continuity notify={notify}/>, Export: <Export {...common}/>,
    Settings: <Settings settings={settings} health={health} refresh={refresh} notify={notify}/>,
  };
  const duration = project?.shots?.reduce((sum, shot) => sum + Number(shot.duration), 0) || 0;
  return <div className="app-shell">
    <aside className={`sidebar ${mobileOpen ? 'open' : ''}`}><div className="brand"><span className="brand-mark"><Clapperboard size={26}/></span><span>Monu AI<small>Animation Studio</small></span><button className="mobile-close" onClick={() => setMobileOpen(false)} aria-label="Close menu"><X size={20}/></button></div>
      <nav>{navigation.map(([name, Icon]) => <button key={name} className={page === name ? 'active' : ''} onClick={() => navigate(name)}><Icon size={19}/><span>{name}</span></button>)}</nav>
      <div className="sidebar-foot"><span className="dot"/> <div>Storybook universe<small>Local workspace</small></div></div>
    </aside>
    <div className="main-shell"><header className="topbar"><button className="mobile-menu" onClick={() => setMobileOpen(true)} aria-label="Open menu"><Menu size={21}/></button><label className="project-select"><span>Project</span><select value={projectId} onChange={e => setProjectId(e.target.value)}>{projects.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</select></label><div className="topbar-right"><span className="duration-display"><SlidersHorizontal size={15}/> {duration}s · {project?.fps || 24} fps</span><span className="saved-indicator"><span className="dot"/> Local</span></div></header>
      <main>{pages[page]}</main>
    </div>
    {notice && <div className={`toast ${notice.error ? 'error' : ''}`} role="status">{notice.message}<button onClick={() => setNotice(null)} aria-label="Dismiss"><X size={15}/></button></div>}
  </div>;
}
