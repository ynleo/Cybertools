import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { useAuth } from "../context/AuthContext";
import { 
  ArrowLeft, Users, Activity, Shield, AlertTriangle, 
  Clock, BarChart3, Eye, CheckCircle, XCircle, Loader2,
  ToggleLeft, ToggleRight
} from "lucide-react";
import { Button } from "../components/ui/button";
import { ScrollArea } from "../components/ui/scroll-area";
import { Badge } from "../components/ui/badge";
import { Switch } from "../components/ui/switch";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function AdminPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [stats, setStats] = useState(null);
  const [logs, setLogs] = useState([]);
  const [flags, setFlags] = useState([]);
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState("overview");
  const [allTools, setAllTools] = useState({});
  const [toolConfig, setToolConfig] = useState({});

  useEffect(() => {
    if (user && user.role !== "admin") {
      navigate("/");
      return;
    }
    fetchData();
  }, [user, navigate]);

  const fetchData = async () => {
    try {
      const [statsRes, logsRes, flagsRes, usersRes, toolsRes, toolConfigRes] = await Promise.all([
        axios.get(`${API}/admin/stats`, { withCredentials: true }),
        axios.get(`${API}/admin/logs?limit=50`, { withCredentials: true }),
        axios.get(`${API}/admin/security-flags`, { withCredentials: true }),
        axios.get(`${API}/admin/users`, { withCredentials: true }),
        axios.get(`${API}/tools/list`).catch(() => ({ data: {} })),
        axios.get(`${API}/admin/tool-config`, { withCredentials: true }).catch(() => ({ data: {} })),
      ]);
      setStats(statsRes.data);
      setLogs(logsRes.data);
      setFlags(flagsRes.data);
      setUsers(usersRes.data);
      setAllTools(toolsRes.data);
      setToolConfig(toolConfigRes.data);
    } catch (error) {
      console.error("Error fetching admin data:", error);
    } finally {
      setLoading(false);
    }
  };

  const clearFlag = async (flagId) => {
    try {
      await axios.post(`${API}/admin/clear-flag/${flagId}`, {}, { withCredentials: true });
      fetchData();
    } catch (error) {
      console.error("Error clearing flag:", error);
    }
  };

  const toggleTool = async (toolId, currentEnabled) => {
    const newEnabled = !currentEnabled;
    setToolConfig(prev => ({ ...prev, [toolId]: { ...prev[toolId], enabled: newEnabled } }));
    try {
      await axios.put(`${API}/admin/tool-config/${toolId}`, { enabled: newEnabled }, { withCredentials: true });
    } catch (error) {
      setToolConfig(prev => ({ ...prev, [toolId]: { ...prev[toolId], enabled: currentEnabled } }));
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-void flex items-center justify-center">
        <Loader2 className="w-8 h-8 text-cyan animate-spin" />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-void grid-pattern" data-testid="admin-page">
      {/* Header */}
      <div className="border-b border-border bg-void/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Button 
              variant="ghost" 
              size="icon" 
              onClick={() => navigate('/')}
              className="text-muted-foreground hover:text-cyan"
              data-testid="back-button"
            >
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <div>
              <h1 className="font-heading text-xl font-bold text-white">Admin Dashboard</h1>
              <p className="text-xs text-muted-foreground font-mono">Security Operations Center</p>
            </div>
          </div>
          <Badge variant="outline" className="border-purple text-purple">ADMIN</Badge>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 py-6">
        {/* Stats Grid */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
          <div className="bg-surface border border-border p-4" data-testid="stat-users">
            <div className="flex items-center gap-2 mb-2">
              <Users className="w-4 h-4 text-cyan" />
              <span className="text-xs text-muted-foreground font-mono">USERS</span>
            </div>
            <p className="font-heading text-2xl font-bold text-white">{stats?.total_users || 0}</p>
          </div>
          
          <div className="bg-surface border border-border p-4" data-testid="stat-scans">
            <div className="flex items-center gap-2 mb-2">
              <Activity className="w-4 h-4 text-cyan" />
              <span className="text-xs text-muted-foreground font-mono">TOTAL SCANS</span>
            </div>
            <p className="font-heading text-2xl font-bold text-white">{stats?.total_scans || 0}</p>
          </div>
          
          <div className="bg-surface border border-border p-4" data-testid="stat-flags">
            <div className="flex items-center gap-2 mb-2">
              <AlertTriangle className="w-4 h-4 text-neon-yellow" />
              <span className="text-xs text-muted-foreground font-mono">ACTIVE FLAGS</span>
            </div>
            <p className="font-heading text-2xl font-bold text-neon-yellow">{stats?.active_flags || 0}</p>
          </div>
          
          <div className="bg-surface border border-border p-4" data-testid="stat-recent">
            <div className="flex items-center gap-2 mb-2">
              <Clock className="w-4 h-4 text-purple" />
              <span className="text-xs text-muted-foreground font-mono">24H ACTIVITY</span>
            </div>
            <p className="font-heading text-2xl font-bold text-white">{stats?.recent_activity_24h || 0}</p>
          </div>
        </div>

        {/* Tabs */}
        <div className="flex gap-2 mb-6 border-b border-border pb-2">
          {["overview", "tools", "logs", "flags", "users"].map(tab => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-4 py-2 font-heading text-xs font-semibold uppercase tracking-wider transition-colors ${
                activeTab === tab 
                  ? "text-cyan border-b-2 border-cyan" 
                  : "text-muted-foreground hover:text-white"
              }`}
              data-testid={`tab-${tab}`}
            >
              {tab}
            </button>
          ))}
        </div>

        {/* Tab Content */}
        {activeTab === "overview" && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Top Tools */}
            <div className="bg-surface border border-border p-6" data-testid="top-tools">
              <div className="flex items-center gap-2 mb-4">
                <BarChart3 className="w-4 h-4 text-cyan" />
                <h3 className="font-heading text-sm font-bold text-white">Top Tools</h3>
              </div>
              <div className="space-y-3">
                {stats?.top_tools?.map((tool, idx) => (
                  <div key={idx} className="flex items-center justify-between">
                    <span className="text-sm text-muted-foreground font-mono">{tool.tool}</span>
                    <div className="flex items-center gap-2">
                      <div className="w-32 h-2 bg-void overflow-hidden">
                        <div 
                          className="h-full bg-cyan" 
                          style={{ width: `${(tool.count / (stats?.top_tools?.[0]?.count || 1)) * 100}%` }}
                        />
                      </div>
                      <span className="text-xs text-cyan font-mono w-8 text-right">{tool.count}</span>
                    </div>
                  </div>
                )) || <p className="text-muted-foreground text-sm">No data yet</p>}
              </div>
            </div>

            {/* Recent Flags */}
            <div className="bg-surface border border-border p-6" data-testid="recent-flags">
              <div className="flex items-center gap-2 mb-4">
                <Shield className="w-4 h-4 text-neon-yellow" />
                <h3 className="font-heading text-sm font-bold text-white">Security Alerts</h3>
              </div>
              <div className="space-y-3">
                {flags.slice(0, 5).map((flag, idx) => (
                  <div key={idx} className="flex items-center justify-between p-2 bg-void border border-border">
                    <div>
                      <p className="text-sm text-white font-mono">{flag.user_email}</p>
                      <p className="text-xs text-muted-foreground">Risk Score: {flag.risk_score}</p>
                    </div>
                    <Badge variant="outline" className={flag.status === "active" ? "border-neon-red text-neon-red" : "border-neon-green text-neon-green"}>
                      {flag.status}
                    </Badge>
                  </div>
                )) || <p className="text-muted-foreground text-sm">No security alerts</p>}
              </div>
            </div>
          </div>
        )}

        {activeTab === "tools" && (
          <div className="bg-surface border border-border" data-testid="tool-manager">
            <div className="p-4 border-b border-border flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ToggleLeft className="w-4 h-4 text-cyan" />
                <h3 className="font-heading text-sm font-bold text-white">Tool Manager</h3>
              </div>
              <span className="text-[10px] text-muted-foreground font-mono">
                {Object.entries(allTools).reduce((s, [, v]) => s + v.length, 0)} total tools
              </span>
            </div>
            <ScrollArea className="h-[600px]">
              <div className="p-4 space-y-6">
                {Object.entries(allTools).map(([category, toolList]) => (
                  <div key={category}>
                    <h4 className="text-xs font-heading font-bold text-cyan uppercase tracking-wider mb-3 flex items-center gap-2">
                      <div className="w-2 h-2 bg-cyan" />
                      {category === 'osint' ? 'RECONNAISSANCE' : category === 'exploitation' ? 'SECURITY TESTING LAB' : category === 'phishing' ? 'THREAT AWARENESS LAB' : category.toUpperCase()}
                      <span className="text-muted-foreground">({toolList.length})</span>
                    </h4>
                    <div className="space-y-1">
                      {toolList.map(tool => {
                        const isEnabled = toolConfig[tool.id]?.enabled !== false;
                        return (
                          <div key={tool.id} className="flex items-center justify-between px-3 py-2 border border-border hover:border-cyan/30 transition-all" data-testid={`tool-toggle-${tool.id}`}>
                            <div className="flex-1 min-w-0 mr-3">
                              <p className={`text-xs font-mono ${isEnabled ? 'text-white' : 'text-muted-foreground'}`}>{tool.name}</p>
                              <p className="text-[10px] text-muted-foreground truncate">{tool.description}</p>
                            </div>
                            <Switch
                              checked={isEnabled}
                              onCheckedChange={() => toggleTool(tool.id, isEnabled)}
                              className="data-[state=checked]:bg-neon-green"
                            />
                          </div>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>
            </ScrollArea>
          </div>
        )}

        {activeTab === "logs" && (
          <div className="bg-surface border border-border" data-testid="logs-panel">
            <div className="p-4 border-b border-border">
              <h3 className="font-heading text-sm font-bold text-white">Activity Logs</h3>
            </div>
            <ScrollArea className="h-[500px]">
              <div className="p-4 space-y-2">
                {logs.map((log, idx) => (
                  <div key={idx} className="flex items-start gap-4 p-3 bg-void border border-border hover:border-cyan/30 transition-colors">
                    <div className={`w-2 h-2 mt-2 ${log.risk_score >= 5 ? 'bg-neon-red' : log.risk_score >= 3 ? 'bg-neon-yellow' : 'bg-neon-green'}`} />
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="text-sm text-white font-mono">{log.user_email}</span>
                        <span className="text-xs text-cyan">{log.action}</span>
                        {log.tool_name && <Badge variant="outline" className="text-[10px]">{log.tool_name}</Badge>}
                      </div>
                      {log.target && <p className="text-xs text-muted-foreground mt-1 truncate">Target: {log.target}</p>}
                      <p className="text-[10px] text-muted-foreground mt-1">{new Date(log.timestamp).toLocaleString()}</p>
                    </div>
                    <div className="text-xs text-muted-foreground font-mono">
                      Risk: {log.risk_score}
                    </div>
                  </div>
                ))}
              </div>
            </ScrollArea>
          </div>
        )}

        {activeTab === "flags" && (
          <div className="bg-surface border border-border" data-testid="flags-panel">
            <div className="p-4 border-b border-border">
              <h3 className="font-heading text-sm font-bold text-white">Security Flags</h3>
            </div>
            <ScrollArea className="h-[500px]">
              <div className="p-4 space-y-2">
                {flags.map((flag, idx) => (
                  <div key={idx} className="flex items-center justify-between p-4 bg-void border border-border">
                    <div>
                      <p className="text-sm text-white font-mono">{flag.user_email}</p>
                      <p className="text-xs text-muted-foreground">User ID: {flag.user_id}</p>
                      <p className="text-xs text-muted-foreground">Risk Score: {flag.risk_score}</p>
                      <p className="text-xs text-muted-foreground">{new Date(flag.timestamp).toLocaleString()}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant="outline" className={flag.status === "active" ? "border-neon-red text-neon-red" : "border-neon-green text-neon-green"}>
                        {flag.status}
                      </Badge>
                      {flag.status === "active" && (
                        <Button 
                          size="sm" 
                          variant="outline" 
                          onClick={() => clearFlag(flag.id)}
                          className="text-xs"
                        >
                          Clear
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
                {flags.length === 0 && <p className="text-muted-foreground text-sm text-center py-8">No security flags</p>}
              </div>
            </ScrollArea>
          </div>
        )}

        {activeTab === "users" && (
          <div className="bg-surface border border-border" data-testid="users-panel">
            <div className="p-4 border-b border-border">
              <h3 className="font-heading text-sm font-bold text-white">Registered Users</h3>
            </div>
            <ScrollArea className="h-[500px]">
              <div className="p-4 space-y-2">
                {users.map((u, idx) => (
                  <div key={idx} className="flex items-center justify-between p-4 bg-void border border-border">
                    <div>
                      <p className="text-sm text-white font-mono">{u.email}</p>
                      <p className="text-xs text-muted-foreground">{u.name}</p>
                      <p className="text-xs text-muted-foreground">Joined: {new Date(u.created_at).toLocaleDateString()}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant="outline" className={u.role === "admin" ? "border-purple text-purple" : "border-cyan text-cyan"}>
                        {u.role}
                      </Badge>
                      {u.status === "suspended" && (
                        <Badge variant="outline" className="border-neon-red text-neon-red">Suspended</Badge>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </ScrollArea>
          </div>
        )}
      </div>
    </div>
  );
}
