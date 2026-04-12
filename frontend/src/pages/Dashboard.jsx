import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { useAuth } from "../context/AuthContext";
import Sidebar from "../components/Sidebar";
import Header from "../components/Header";
import ToolCard from "../components/ToolCard";
import SettingsPanel from "../components/SettingsPanel";
import NotificationsPanel from "../components/NotificationsPanel";
import { getToolStats } from "../utils/statsTracker";
import { ScrollArea } from "../components/ui/scroll-area";
import { ChevronDown, ChevronRight, Activity, Target, BarChart3, Shield, Clock, BookOpen } from "lucide-react";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const CATEGORY_LABELS = {
  osint: "RECONNAISSANCE (OSINT)",
  exploitation: "SECURITY TESTING LAB",
  stress: "NETWORK STRESS SIMULATION",
  phishing: "THREAT AWARENESS LAB",
  advanced: "ADVANCED SECURITY SYSTEMS"
};

const CATEGORY_COLORS = {
  osint: "bg-cyan",
  exploitation: "bg-purple",
  stress: "bg-neon-red",
  phishing: "bg-neon-yellow",
  advanced: "bg-neon-green"
};

const MODE_CONFIG = {
  beginner: { label: "BEGINNER", color: "text-neon-green", categories: ["osint"] },
  learning: { label: "LEARNING", color: "text-cyan", categories: ["osint", "phishing", "advanced"] },
  lab: { label: "LAB MODE", color: "text-neon-yellow", categories: ["osint", "exploitation", "stress", "phishing", "advanced"] },
  expert: { label: "EXPERT", color: "text-neon-red", categories: ["osint", "exploitation", "stress", "phishing", "advanced"] }
};

export default function Dashboard() {
  const { user } = useAuth();
  const [tools, setTools] = useState({});
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("all");
  const [loading, setLoading] = useState(true);
  const [settings, setSettings] = useState({ mode: "lab", safe_simulation: true, ethical_confirmation: true, theme: "cyber", animation_intensity: "medium", compact_view: false, enabled_categories: { osint: true, exploitation: true, stress: true, phishing: true, advanced: true } });
  const [overview, setOverview] = useState(null);
  const [localStats, setLocalStats] = useState({ toolsUsed: [], totalScans: 0 });
  const [dbStats, setDbStats] = useState(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [collapsedCategories, setCollapsedCategories] = useState({});
  const navigate = useNavigate();

  useEffect(() => { fetchTools(); fetchSettings(); fetchOverview(); loadLocalStats(); fetchDbStats(); }, []);

  const loadLocalStats = () => {
    try {
      setLocalStats(getToolStats());
    } catch (e) { /* use defaults */ }
  };

  const fetchDbStats = async () => {
    try {
      const { data } = await axios.get(`${API}/stats/me`, { withCredentials: true });
      setDbStats(data);
    } catch (e) { /* silent */ }
  };

  const getMergedStats = () => {
    const backendScans = overview?.total_scans || 0;
    const backendUnique = overview?.unique_tools_used || 0;
    const localScans = localStats.totalScans || 0;
    const localUnique = Array.isArray(localStats.toolsUsed) ? localStats.toolsUsed.length : 0;
    const mongoScans = dbStats?.total_scans || 0;
    const mongoUnique = dbStats?.tools_used || 0;
    const totalTools = getAllTools().length || 48;
    const scans = Math.max(backendScans, localScans, mongoScans);
    const unique = Math.max(backendUnique, localUnique, mongoUnique);
    const progress = Math.min(100, Math.round((unique / totalTools) * 100));
    return { scans, unique, progress, totalTools };
  };

  const fetchTools = async () => {
    try {
      const { data } = await axios.get(`${API}/tools/list`);
      setTools(data);
    } catch (e) { console.error(e); }
    setLoading(false);
  };

  const fetchSettings = async () => {
    try {
      const { data } = await axios.get(`${API}/settings`, { withCredentials: true });
      setSettings(prev => ({ ...prev, ...data }));
    } catch (e) { /* use defaults */ }
  };

  const fetchOverview = async () => {
    try {
      const { data } = await axios.get(`${API}/dashboard/overview`, { withCredentials: true });
      setOverview(data);
    } catch (e) { /* silent */ }
  };

  const updateSettings = async (updates) => {
    const newSettings = { ...settings, ...updates };
    setSettings(newSettings);
    try {
      await axios.put(`${API}/settings`, updates, { withCredentials: true });
    } catch (e) { console.error(e); }
  };

  const getAllTools = () => {
    const all = [];
    Object.entries(tools).forEach(([cat, list]) => list.forEach(t => all.push({ ...t, category: cat })));
    return all;
  };

  const getVisibleCategories = () => {
    const modeConfig = MODE_CONFIG[settings.mode] || MODE_CONFIG.lab;
    return Object.keys(tools).filter(cat =>
      modeConfig.categories.includes(cat) &&
      settings.enabled_categories?.[cat] !== false
    );
  };

  const getFilteredTools = () => {
    let filtered = getAllTools();
    const visible = getVisibleCategories();
    filtered = filtered.filter(t => visible.includes(t.category));
    if (selectedCategory !== "all") filtered = filtered.filter(t => t.category === selectedCategory);
    if (searchQuery) {
      const q = searchQuery.toLowerCase();
      filtered = filtered.filter(t => t.name.toLowerCase().includes(q) || t.description.toLowerCase().includes(q));
    }
    return filtered;
  };

  const specialToolRoutes = {
    "deep-link-scanner": "/tool/deep-link-scanner", "vuln-simulator": "/tool/vuln-simulator",
    "ai-copilot": "/tool/ai-copilot", "threat-dashboard": "/tool/threat-dashboard",
    "encryption-lab": "/tool/encryption-lab", "control-center": "/tool/control-center",
    "fraud-detector": "/tool/fraud-detector", "file-scanner": "/tool/file-scanner",
    "behavior-analysis": "/tool/behavior-analysis"
  };

  const handleToolClick = (tool) => {
    navigate(specialToolRoutes[tool.id] || `/tool/${tool.id}`);
  };

  const toggleCategory = (cat) => {
    setCollapsedCategories(prev => ({ ...prev, [cat]: !prev[cat] }));
  };

  const modeConfig = MODE_CONFIG[settings.mode] || MODE_CONFIG.lab;

  return (
    <div className="flex h-screen bg-void" data-testid="dashboard">
      <Sidebar
        selectedCategory={selectedCategory}
        setSelectedCategory={setSelectedCategory}
        tools={tools}
        categoryLabels={CATEGORY_LABELS}
        settings={settings}
        visibleCategories={getVisibleCategories()}
      />

      <div className="flex-1 flex flex-col md:ml-64">
        <Header
          searchQuery={searchQuery}
          setSearchQuery={setSearchQuery}
          settings={settings}
          modeConfig={modeConfig}
          onSettingsClick={() => { setSettingsOpen(true); setNotificationsOpen(false); }}
          onNotificationsClick={() => { setNotificationsOpen(true); setSettingsOpen(false); }}
        />

        <ScrollArea className="flex-1 p-4 md:p-6">
          <div className="max-w-7xl mx-auto">
            {/* Overview Panel */}
            {(() => { const ms = getMergedStats(); return (
            <div className="mb-6 grid grid-cols-2 md:grid-cols-4 gap-3" data-testid="overview-panel">
              <div className="p-4 border border-cyan/30 bg-cyan/5">
                <div className="flex items-center gap-2 mb-2">
                  <Shield className="w-4 h-4 text-cyan" />
                  <span className="text-[10px] font-mono text-cyan uppercase">System Mode</span>
                </div>
                <p className={`font-heading text-lg font-bold ${modeConfig.color}`}>{modeConfig.label}</p>
                <p className="text-[10px] text-muted-foreground font-mono mt-1">
                  {settings.safe_simulation ? "SAFE SIMULATION ONLY" : "UNRESTRICTED"}
                </p>
              </div>
              <div className="p-4 border border-border bg-surface" data-testid="tools-used-stat">
                <div className="flex items-center gap-2 mb-2">
                  <Target className="w-4 h-4 text-purple" />
                  <span className="text-[10px] font-mono text-muted-foreground uppercase">Tools Used</span>
                </div>
                <p className="font-heading text-lg font-bold text-white">{ms.unique}<span className="text-muted-foreground text-sm">/{ms.totalTools}</span></p>
              </div>
              <div className="p-4 border border-border bg-surface" data-testid="total-scans-stat">
                <div className="flex items-center gap-2 mb-2">
                  <Activity className="w-4 h-4 text-neon-green" />
                  <span className="text-[10px] font-mono text-muted-foreground uppercase">Total Scans</span>
                </div>
                <p className="font-heading text-lg font-bold text-white">{ms.scans}</p>
              </div>
              <div className="p-4 border border-border bg-surface" data-testid="skill-progress-stat">
                <div className="flex items-center gap-2 mb-2">
                  <BarChart3 className="w-4 h-4 text-neon-yellow" />
                  <span className="text-[10px] font-mono text-muted-foreground uppercase">Skill Progress</span>
                </div>
                <div className="flex items-center gap-2">
                  <div className="flex-1 h-2 bg-void border border-border overflow-hidden">
                    <div className="h-full bg-neon-green transition-all duration-1000" style={{ width: `${ms.progress}%` }} />
                  </div>
                  <span className="text-xs font-mono text-neon-green font-bold">{ms.progress}%</span>
                </div>
              </div>
            </div>
            ); })()}

            {/* Safety Banner */}
            <div className="mb-6 p-3 border border-neon-green/30 bg-neon-green/5 flex items-center justify-between" data-testid="safety-banner">
              <div className="flex items-center gap-3">
                <Shield className="w-4 h-4 text-neon-green flex-shrink-0" />
                <p className="text-[11px] text-neon-green/80 font-mono">
                  SIMULATED ENVIRONMENT ONLY — Educational cybersecurity toolkit
                </p>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => navigate('/learning-labs')}
                  className="flex items-center gap-1.5 px-3 py-1 border border-neon-yellow/40 text-[10px] font-mono text-neon-yellow hover:bg-neon-yellow/10 transition-colors flex-shrink-0"
                  data-testid="learning-labs-link"
                >
                  <BookOpen className="w-3 h-3" />
                  LEARNING LABS
                </button>
                <button
                  onClick={() => navigate('/compare')}
                  className="flex items-center gap-1.5 px-3 py-1 border border-cyan/40 text-[10px] font-mono text-cyan hover:bg-cyan/10 transition-colors flex-shrink-0"
                  data-testid="compare-link"
                >
                  <BarChart3 className="w-3 h-3" />
                  COMPARE MODE
                </button>
              </div>
            </div>

            {/* Recent Activity (compact) */}
            {overview?.recent_activity?.length > 0 && (
              <div className="mb-6 p-4 border border-border bg-surface" data-testid="recent-activity">
                <div className="flex items-center gap-2 mb-3">
                  <Clock className="w-3.5 h-3.5 text-muted-foreground" />
                  <span className="text-[10px] font-mono text-muted-foreground uppercase tracking-wider">Recent Activity</span>
                </div>
                <div className="flex gap-2 overflow-x-auto pb-1">
                  {overview.recent_activity.slice(0, 5).map((a, i) => (
                    <div key={i} className="flex-shrink-0 px-3 py-1.5 bg-void border border-border text-[10px] font-mono text-muted-foreground">
                      <span className="text-cyan">{a.tool_name || a.action}</span>
                      {a.target && <span className="ml-1 text-muted-foreground/60">({a.target?.slice(0, 20)})</span>}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Tools Grid */}
            {loading ? (
              <div className="flex items-center justify-center h-64">
                <div className="text-cyan animate-pulse-glow font-mono">LOADING MODULES...</div>
              </div>
            ) : searchQuery ? (
              <div className="mb-8">
                <h2 className="font-heading text-base font-bold text-white mb-4">
                  RESULTS: "{searchQuery}" <span className="text-muted-foreground text-xs font-mono">({getFilteredTools().length})</span>
                </h2>
                <div className={`grid gap-3 ${settings.compact_view ? 'grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-5' : 'grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4'}`}>
                  {getFilteredTools().map((tool, i) => (
                    <ToolCard key={tool.id} tool={tool} category={tool.category} index={i} onClick={() => handleToolClick(tool)} compact={settings.compact_view} mode={settings.mode} />
                  ))}
                </div>
              </div>
            ) : selectedCategory !== "all" ? (
              <div className="mb-8">
                <div className="flex items-center gap-3 mb-4">
                  <div className={`w-2 h-2 ${CATEGORY_COLORS[selectedCategory] || 'bg-cyan'}`} />
                  <h2 className="font-heading text-base font-bold text-white">{CATEGORY_LABELS[selectedCategory]}</h2>
                  <span className="text-xs text-muted-foreground font-mono">({getFilteredTools().length})</span>
                </div>
                <div className={`grid gap-3 ${settings.compact_view ? 'grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-5' : 'grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4'}`}>
                  {getFilteredTools().map((tool, i) => (
                    <ToolCard key={tool.id} tool={tool} category={tool.category} index={i} onClick={() => handleToolClick(tool)} compact={settings.compact_view} mode={settings.mode} />
                  ))}
                </div>
              </div>
            ) : (
              getVisibleCategories().map(cat => {
                const list = tools[cat] || [];
                const isCollapsed = collapsedCategories[cat];
                return (
                  <div key={cat} className="mb-6" data-testid={`category-${cat}`}>
                    <button onClick={() => toggleCategory(cat)} className="flex items-center gap-3 mb-3 w-full text-left group" data-testid={`toggle-${cat}`}>
                      {isCollapsed ? <ChevronRight className="w-4 h-4 text-muted-foreground" /> : <ChevronDown className="w-4 h-4 text-muted-foreground" />}
                      <div className={`w-2 h-2 ${CATEGORY_COLORS[cat]}`} />
                      <h2 className="font-heading text-sm font-bold text-white tracking-wide group-hover:text-cyan transition-colors">{CATEGORY_LABELS[cat]}</h2>
                      <span className="text-[10px] text-muted-foreground font-mono">({list.length})</span>
                      <span className="text-[9px] text-muted-foreground/50 font-mono ml-auto hidden sm:inline">SIMULATION ONLY</span>
                    </button>
                    {!isCollapsed && (
                      <div className={`grid gap-3 ${settings.compact_view ? 'grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-5' : 'grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4'}`}>
                        {list.map((tool, i) => (
                          <ToolCard key={tool.id} tool={tool} category={cat} index={i} onClick={() => handleToolClick(tool)} compact={settings.compact_view} mode={settings.mode} />
                        ))}
                      </div>
                    )}
                  </div>
                );
              })
            )}

            <div className="mt-8 pt-4 border-t border-border text-center">
              <p className="text-[10px] text-muted-foreground font-mono">
                YN CYBER TOOLKIT v2.0 // EDUCATIONAL PURPOSES ONLY // SIMULATED ENVIRONMENT
              </p>
            </div>
          </div>
        </ScrollArea>
      </div>

      {/* Settings Panel */}
      {settingsOpen && <SettingsPanel settings={settings} onUpdate={updateSettings} onClose={() => setSettingsOpen(false)} />}
      {/* Notifications Panel */}
      {notificationsOpen && <NotificationsPanel onClose={() => setNotificationsOpen(false)} />}
    </div>
  );
}
