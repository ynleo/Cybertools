import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { 
  ArrowLeft, Monitor, Shield, ShieldCheck, ShieldAlert, ShieldX,
  Activity, Users, Zap, Clock, RefreshCw, AlertTriangle
} from "lucide-react";
import { Button } from "../components/ui/button";
import { Badge } from "../components/ui/badge";
import { Progress } from "../components/ui/progress";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function ControlCenterPage() {
  const navigate = useNavigate();
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [pulseActive, setPulseActive] = useState(true);

  const fetchStatus = async () => {
    try {
      const response = await axios.get(`${API}/system-status`, { withCredentials: true });
      setStatus(response.data);
    } catch (error) {
      console.error("Error fetching status:", error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStatus();
    const interval = setInterval(fetchStatus, 5000);
    return () => clearInterval(interval);
  }, []);

  const getStatusIcon = () => {
    if (!status) return <Shield className="w-24 h-24 text-muted-foreground" />;
    switch (status.status) {
      case "SECURE": return <ShieldCheck className="w-24 h-24 text-neon-green" />;
      case "AT RISK": return <ShieldAlert className="w-24 h-24 text-neon-yellow animate-pulse" />;
      case "COMPROMISED": return <ShieldX className="w-24 h-24 text-neon-red animate-pulse" />;
      default: return <Shield className="w-24 h-24 text-cyan" />;
    }
  };

  const getStatusColor = () => ({
    SECURE: "border-neon-green text-neon-green",
    "AT RISK": "border-neon-yellow text-neon-yellow",
    COMPROMISED: "border-neon-red text-neon-red"
  })[status?.status] || "border-cyan text-cyan";

  return (
    <div className="min-h-screen bg-void" data-testid="control-center-page">
      {/* Animated background grid */}
      <div className="fixed inset-0 grid-pattern opacity-30"></div>
      
      {/* Scanning pulse effect */}
      {pulseActive && (
        <div className="fixed inset-0 pointer-events-none">
          <div className="absolute inset-0 bg-gradient-radial from-cyan/5 to-transparent animate-pulse"></div>
        </div>
      )}

      <div className="relative z-10">
        {/* Header */}
        <div className="border-b border-border bg-void/90 backdrop-blur-md sticky top-0 z-50">
          <div className="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between">
            <div className="flex items-center gap-4">
              <Button variant="ghost" size="icon" onClick={() => navigate('/')} className="text-muted-foreground hover:text-cyan">
                <ArrowLeft className="w-5 h-5" />
              </Button>
              <div>
                <h1 className="font-heading text-xl font-bold text-white flex items-center gap-2">
                  <Monitor className="w-5 h-5 text-cyan" />
                  Control Center
                </h1>
                <p className="text-xs text-muted-foreground font-mono">SOC-Style Command Dashboard</p>
              </div>
            </div>
            <div className="flex items-center gap-4">
              <div className="flex items-center gap-2">
                <div className={`w-2 h-2 rounded-full ${status?.status === 'SECURE' ? 'bg-neon-green' : 'bg-neon-red'} animate-pulse`}></div>
                <span className="text-xs font-mono text-muted-foreground">LIVE</span>
              </div>
              <Button variant="outline" size="sm" onClick={fetchStatus} className="border-cyan text-cyan">
                <RefreshCw className="w-4 h-4" />
              </Button>
            </div>
          </div>
        </div>

        <div className="max-w-7xl mx-auto px-4 py-8">
          {/* Main Status Display */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
            {/* Security Score */}
            <div className="lg:col-span-1 bg-surface border-2 border-border p-8 text-center relative overflow-hidden">
              <div className="absolute inset-0 bg-gradient-to-b from-transparent to-black/20"></div>
              <div className="relative z-10">
                {getStatusIcon()}
                <div className={`font-heading text-6xl font-black mt-4 ${
                  status?.security_score >= 80 ? 'text-neon-green' :
                  status?.security_score >= 60 ? 'text-neon-yellow' :
                  'text-neon-red'
                }`}>
                  {status?.security_score || '--'}
                </div>
                <p className="text-xs text-muted-foreground mt-2 font-mono">SECURITY SCORE</p>
                <Badge variant="outline" className={`mt-4 text-lg px-6 py-2 ${getStatusColor()}`}>
                  {status?.status || 'LOADING...'}
                </Badge>
              </div>
              
              {/* Decorative corner elements */}
              <div className="absolute top-0 left-0 w-8 h-8 border-l-2 border-t-2 border-cyan/30"></div>
              <div className="absolute top-0 right-0 w-8 h-8 border-r-2 border-t-2 border-cyan/30"></div>
              <div className="absolute bottom-0 left-0 w-8 h-8 border-l-2 border-b-2 border-cyan/30"></div>
              <div className="absolute bottom-0 right-0 w-8 h-8 border-r-2 border-b-2 border-cyan/30"></div>
            </div>

            {/* Metrics */}
            <div className="lg:col-span-2 grid grid-cols-2 md:grid-cols-4 gap-4">
              <div className="bg-surface border border-border p-6 relative group hover:border-cyan/50 transition-colors">
                <Users className="w-6 h-6 text-cyan mb-3" />
                <div className="font-heading text-3xl font-bold text-white">{status?.metrics?.total_users || 0}</div>
                <p className="text-xs text-muted-foreground mt-1">Total Users</p>
                <div className="absolute inset-0 bg-gradient-to-r from-cyan/0 to-cyan/5 opacity-0 group-hover:opacity-100 transition-opacity"></div>
              </div>
              
              <div className="bg-surface border border-border p-6 relative group hover:border-purple/50 transition-colors">
                <Activity className="w-6 h-6 text-purple mb-3" />
                <div className="font-heading text-3xl font-bold text-white">{status?.metrics?.total_scans || 0}</div>
                <p className="text-xs text-muted-foreground mt-1">Total Scans</p>
              </div>
              
              <div className="bg-surface border border-border p-6 relative group hover:border-neon-red/50 transition-colors">
                <AlertTriangle className="w-6 h-6 text-neon-red mb-3" />
                <div className="font-heading text-3xl font-bold text-neon-red">{status?.metrics?.active_threats || 0}</div>
                <p className="text-xs text-muted-foreground mt-1">Active Threats</p>
              </div>
              
              <div className="bg-surface border border-border p-6 relative group hover:border-neon-green/50 transition-colors">
                <Shield className="w-6 h-6 text-neon-green mb-3" />
                <div className="font-heading text-3xl font-bold text-neon-green">{status?.metrics?.blocked_attacks || 0}</div>
                <p className="text-xs text-muted-foreground mt-1">Blocked</p>
              </div>
            </div>
          </div>

          {/* System Health Bar */}
          <div className="bg-surface border border-border p-6 mb-8">
            <div className="flex items-center justify-between mb-4">
              <span className="font-heading text-sm font-bold text-white">SYSTEM HEALTH</span>
              <span className="text-xs text-muted-foreground font-mono">Uptime: {status?.metrics?.uptime || '--'}</span>
            </div>
            <Progress 
              value={status?.security_score || 0} 
              className={`h-4 ${
                status?.security_score >= 80 ? '[&>div]:bg-neon-green' :
                status?.security_score >= 60 ? '[&>div]:bg-neon-yellow' :
                '[&>div]:bg-neon-red'
              }`}
            />
          </div>

          {/* Recent Events */}
          <div className="bg-surface border border-border">
            <div className="p-4 border-b border-border flex items-center gap-2">
              <Clock className="w-4 h-4 text-cyan" />
              <span className="font-heading text-sm font-bold text-white">RECENT EVENTS</span>
            </div>
            <div className="p-4 space-y-3 font-mono text-sm">
              {status?.recent_events?.map((event, idx) => (
                <div key={idx} className="flex items-center gap-4 p-3 bg-void border border-border hover:border-cyan/30 transition-colors">
                  <div className={`w-2 h-2 ${
                    event.type === 'alert' ? 'bg-neon-red' :
                    event.type === 'scan' ? 'bg-cyan' :
                    'bg-neon-green'
                  }`}></div>
                  <span className="flex-1 text-muted-foreground">{event.description}</span>
                  <span className="text-xs text-muted-foreground">{event.time}</span>
                </div>
              )) || (
                <p className="text-muted-foreground text-center py-4">No recent events</p>
              )}
            </div>
          </div>

          {/* Quick Actions */}
          <div className="mt-8 grid grid-cols-2 md:grid-cols-4 gap-4">
            <Button 
              onClick={() => navigate('/tool/deep-link-scanner')} 
              variant="outline" 
              className="h-20 border-cyan/30 hover:border-cyan hover:bg-cyan/10"
            >
              <div className="text-center">
                <Zap className="w-6 h-6 mx-auto mb-2 text-cyan" />
                <span className="text-xs">Deep Link Scanner</span>
              </div>
            </Button>
            
            <Button 
              onClick={() => navigate('/tool/vuln-simulator')} 
              variant="outline" 
              className="h-20 border-neon-red/30 hover:border-neon-red hover:bg-neon-red/10"
            >
              <div className="text-center">
                <AlertTriangle className="w-6 h-6 mx-auto mb-2 text-neon-red" />
                <span className="text-xs">Vuln Simulator</span>
              </div>
            </Button>
            
            <Button 
              onClick={() => navigate('/tool/threat-dashboard')} 
              variant="outline" 
              className="h-20 border-purple/30 hover:border-purple hover:bg-purple/10"
            >
              <div className="text-center">
                <Activity className="w-6 h-6 mx-auto mb-2 text-purple" />
                <span className="text-xs">Threat Feed</span>
              </div>
            </Button>
            
            <Button 
              onClick={() => navigate('/admin')} 
              variant="outline" 
              className="h-20 border-neon-green/30 hover:border-neon-green hover:bg-neon-green/10"
            >
              <div className="text-center">
                <Shield className="w-6 h-6 mx-auto mb-2 text-neon-green" />
                <span className="text-xs">Admin Panel</span>
              </div>
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
