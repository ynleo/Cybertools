import { 
  Shield, 
  Eye, 
  Zap, 
  Fish, 
  LayoutGrid,
  EyeOff,
  Terminal,
  LogOut,
  Settings,
  Key,
  User,
  Cpu
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useNavigate } from "react-router-dom";
import { Switch } from "./ui/switch";
import { ScrollArea } from "./ui/scroll-area";
import { Button } from "./ui/button";

const categoryIcons = {
  osint: Eye,
  exploitation: Terminal,
  stress: Zap,
  phishing: Fish
};

export default function Sidebar({ 
  selectedCategory, 
  setSelectedCategory, 
  tools, 
  categoryLabels,
  stealthMode,
  setStealthMode
}) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const categories = [
    { id: "all", label: "ALL TOOLS", icon: LayoutGrid },
    { id: "osint", label: "OSINT", icon: Eye },
    { id: "exploitation", label: "EXPLOIT", icon: Terminal },
    { id: "stress", label: "STRESS", icon: Zap },
    { id: "phishing", label: "PHISHING", icon: Fish },
    { id: "advanced", label: "ADVANCED", icon: Cpu },
  ];

  const getToolCount = (categoryId) => {
    if (categoryId === "all") {
      return Object.values(tools).flat().length;
    }
    return tools[categoryId]?.length || 0;
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <aside className="fixed left-0 top-0 h-screen w-64 border-r border-border bg-void hidden md:flex flex-col z-40" data-testid="sidebar">
      {/* Logo */}
      <div className="p-6 border-b border-border">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 bg-cyan/10 border border-cyan/50 flex items-center justify-center">
            <Shield className="w-6 h-6 text-cyan" />
          </div>
          <div>
            <h1 className="font-heading text-lg font-black text-white tracking-tight">
              YN<span className="text-cyan">TOOLKIT</span>
            </h1>
            <p className="text-[10px] text-muted-foreground font-mono">ARGUS LITE v2.0</p>
          </div>
        </div>
      </div>

      {/* User Info */}
      {user && (
        <div className="p-4 border-b border-border">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-purple/20 border border-purple/50 flex items-center justify-center">
              <User className="w-4 h-4 text-purple" />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm text-white font-mono truncate">{user.name || user.email}</p>
              <p className="text-[10px] text-muted-foreground uppercase">{user.role}</p>
            </div>
          </div>
          {user.role === "admin" && (
            <Button
              onClick={() => navigate("/admin")}
              variant="outline"
              size="sm"
              className="w-full mt-3 text-xs border-purple/50 text-purple hover:bg-purple/10"
              data-testid="admin-button"
            >
              <Settings className="w-3 h-3 mr-2" />
              Admin Panel
            </Button>
          )}
        </div>
      )}

      {/* Navigation */}
      <ScrollArea className="flex-1 py-4">
        <nav className="px-3 space-y-1">
          {categories.map(cat => {
            const Icon = cat.icon;
            const isActive = selectedCategory === cat.id;
            const count = getToolCount(cat.id);
            
            return (
              <button
                key={cat.id}
                onClick={() => setSelectedCategory(cat.id)}
                className={`w-full flex items-center justify-between px-3 py-2.5 text-left transition-all group ${
                  isActive 
                    ? 'bg-cyan/10 border-l-2 border-cyan text-cyan' 
                    : 'border-l-2 border-transparent text-muted-foreground hover:text-white hover:bg-surface'
                }`}
                data-testid={`nav-${cat.id}`}
              >
                <div className="flex items-center gap-3">
                  <Icon className={`w-4 h-4 ${isActive ? 'text-cyan' : 'text-muted-foreground group-hover:text-white'}`} />
                  <span className="font-heading text-xs font-semibold tracking-wide">{cat.label}</span>
                </div>
                <span className={`text-[10px] font-mono ${isActive ? 'text-cyan' : 'text-muted-foreground'}`}>
                  {count}
                </span>
              </button>
            );
          })}
        </nav>

        {/* Category descriptions */}
        <div className="px-6 mt-6">
          <div className="text-[10px] text-muted-foreground font-mono uppercase tracking-widest mb-3">
            MODULES
          </div>
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <div className="w-1.5 h-1.5 bg-cyan"></div>
              <span className="text-xs text-muted-foreground">Reconnaissance</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-1.5 h-1.5 bg-purple"></div>
              <span className="text-xs text-muted-foreground">Exploitation</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-1.5 h-1.5 bg-neon-red"></div>
              <span className="text-xs text-muted-foreground">Stress Testing</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-1.5 h-1.5 bg-neon-yellow"></div>
              <span className="text-xs text-muted-foreground">Phishing Sim</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-1.5 h-1.5 bg-neon-green"></div>
              <span className="text-xs text-muted-foreground">Advanced</span>
            </div>
          </div>
        </div>

        {/* API Key (if user) */}
        {user?.api_key && (
          <div className="px-4 mt-6">
            <div className="p-3 bg-surface border border-border">
              <div className="flex items-center gap-2 mb-2">
                <Key className="w-3 h-3 text-neon-green" />
                <span className="text-[10px] text-muted-foreground font-mono uppercase">API Key</span>
              </div>
              <p className="text-[10px] text-cyan font-mono break-all">{user.api_key.slice(0, 20)}...</p>
            </div>
          </div>
        )}
      </ScrollArea>

      {/* Bottom Section */}
      <div className="border-t border-border">
        {/* Stealth Mode */}
        <div className="p-4 border-b border-border">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              {stealthMode ? (
                <EyeOff className="w-4 h-4 text-neon-green" />
              ) : (
                <Eye className="w-4 h-4 text-muted-foreground" />
              )}
              <span className="text-xs font-mono text-muted-foreground">STEALTH</span>
            </div>
            <Switch 
              checked={stealthMode}
              onCheckedChange={setStealthMode}
              className="data-[state=checked]:bg-neon-green"
              data-testid="stealth-toggle"
            />
          </div>
          {stealthMode && (
            <p className="text-[10px] text-neon-green font-mono mt-2 animate-pulse">
              STEALTH MODE ACTIVE
            </p>
          )}
        </div>

        {/* Logout */}
        <div className="p-4">
          <Button
            onClick={handleLogout}
            variant="ghost"
            className="w-full justify-start text-muted-foreground hover:text-neon-red hover:bg-neon-red/10"
            data-testid="logout-button"
          >
            <LogOut className="w-4 h-4 mr-2" />
            <span className="text-xs font-mono">LOGOUT</span>
          </Button>
        </div>
      </div>
    </aside>
  );
}
