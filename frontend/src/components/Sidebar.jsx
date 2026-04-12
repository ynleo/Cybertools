import {
  Shield, Eye, Zap, LayoutGrid, Terminal, LogOut,
  Settings as SettingsIcon, Key, User, Cpu, ShieldAlert
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useNavigate } from "react-router-dom";
import { ScrollArea } from "./ui/scroll-area";
import { Button } from "./ui/button";

const categoryIcons = {
  osint: Eye,
  exploitation: Terminal,
  stress: Zap,
  phishing: ShieldAlert,
  advanced: Cpu
};

const SIDEBAR_LABELS = {
  all: "ALL TOOLS",
  osint: "RECON",
  exploitation: "SECURITY LAB",
  stress: "NETWORK",
  phishing: "THREAT LAB",
  advanced: "ADVANCED",
};

export default function Sidebar({ selectedCategory, setSelectedCategory, tools, settings, visibleCategories }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const categories = [
    { id: "all", label: SIDEBAR_LABELS.all, icon: LayoutGrid },
    ...Object.keys(categoryIcons)
      .filter(id => (visibleCategories || []).includes(id))
      .map(id => ({ id, label: SIDEBAR_LABELS[id] || id.toUpperCase(), icon: categoryIcons[id] }))
  ];

  const getToolCount = (id) => {
    if (id === "all") return Object.entries(tools).filter(([k]) => (visibleCategories || []).includes(k)).reduce((s, [, v]) => s + v.length, 0);
    return tools[id]?.length || 0;
  };

  return (
    <aside className="fixed left-0 top-0 h-screen w-64 border-r border-border bg-void hidden md:flex flex-col z-40" data-testid="sidebar">
      <div className="p-5 border-b border-border">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 bg-cyan/10 border border-cyan/50 flex items-center justify-center">
            <Shield className="w-5 h-5 text-cyan" />
          </div>
          <div>
            <h1 className="font-heading text-base font-black text-white tracking-tight">YN<span className="text-cyan">TOOLKIT</span></h1>
            <p className="text-[9px] text-muted-foreground font-mono">ARGUS LITE // SIMULATION ONLY</p>
          </div>
        </div>
      </div>

      {user && (
        <div className="p-3 border-b border-border">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 bg-purple/20 border border-purple/50 flex items-center justify-center">
              <User className="w-3.5 h-3.5 text-purple" />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-xs text-white font-mono truncate">{user.name || user.email}</p>
              <p className="text-[9px] text-muted-foreground uppercase">{user.role}</p>
            </div>
          </div>
          {user.role === "admin" && (
            <Button onClick={() => navigate("/admin")} variant="outline" size="sm" className="w-full mt-2 text-[10px] border-purple/50 text-purple hover:bg-purple/10 h-7" data-testid="admin-button">
              <SettingsIcon className="w-3 h-3 mr-1.5" />Admin Panel
            </Button>
          )}
        </div>
      )}

      <ScrollArea className="flex-1 py-3">
        <nav className="px-2 space-y-0.5">
          {categories.map(cat => {
            const Icon = cat.icon;
            const isActive = selectedCategory === cat.id;
            return (
              <button
                key={cat.id}
                onClick={() => setSelectedCategory(cat.id)}
                className={`w-full flex items-center justify-between px-3 py-2 text-left transition-all ${isActive ? 'bg-cyan/10 border-l-2 border-cyan text-cyan' : 'border-l-2 border-transparent text-muted-foreground hover:text-white hover:bg-surface'}`}
                data-testid={`nav-${cat.id}`}
              >
                <div className="flex items-center gap-2.5">
                  <Icon className={`w-3.5 h-3.5 ${isActive ? 'text-cyan' : ''}`} />
                  <span className="font-heading text-[11px] font-semibold tracking-wide">{cat.label}</span>
                </div>
                <span className={`text-[9px] font-mono ${isActive ? 'text-cyan' : 'text-muted-foreground'}`}>{getToolCount(cat.id)}</span>
              </button>
            );
          })}
        </nav>

        {user?.api_key && (
          <div className="px-3 mt-4">
            <div className="p-2.5 bg-surface border border-border">
              <div className="flex items-center gap-1.5 mb-1">
                <Key className="w-3 h-3 text-neon-green" />
                <span className="text-[9px] text-muted-foreground font-mono uppercase">API Key</span>
              </div>
              <p className="text-[9px] text-cyan font-mono break-all">{user.api_key.slice(0, 20)}...</p>
            </div>
          </div>
        )}
      </ScrollArea>

      <div className="border-t border-border p-3">
        <Button onClick={async () => { await logout(); navigate("/login"); }} variant="ghost" className="w-full justify-start text-muted-foreground hover:text-neon-red hover:bg-neon-red/10 h-8" data-testid="logout-button">
          <LogOut className="w-3.5 h-3.5 mr-2" />
          <span className="text-[10px] font-mono">LOGOUT</span>
        </Button>
      </div>
    </aside>
  );
}
