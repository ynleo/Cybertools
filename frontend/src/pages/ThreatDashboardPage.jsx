import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { 
  ArrowLeft, Activity, Globe, Shield, AlertTriangle, 
  RefreshCw, Zap, Target, TrendingUp, Clock
} from "lucide-react";
import { Button } from "../components/ui/button";
import { ScrollArea } from "../components/ui/scroll-area";
import { Badge } from "../components/ui/badge";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function ThreatDashboardPage() {
  const navigate = useNavigate();
  const [feed, setFeed] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [autoRefresh, setAutoRefresh] = useState(true);

  const fetchFeed = async () => {
    try {
      const response = await axios.get(`${API}/threat-feed`, { withCredentials: true });
      setFeed(response.data.feed);
      setStats(response.data.stats);
    } catch (error) {
      console.error("Error fetching threat feed:", error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchFeed();
    
    if (autoRefresh) {
      const interval = setInterval(fetchFeed, 10000);
      return () => clearInterval(interval);
    }
  }, [autoRefresh]);

  const getSeverityColor = (severity) => ({
    CRITICAL: "border-neon-red text-neon-red bg-neon-red/10",
    HIGH: "border-orange-500 text-orange-500 bg-orange-500/10",
    MEDIUM: "border-neon-yellow text-neon-yellow bg-neon-yellow/10",
    LOW: "border-cyan text-cyan bg-cyan/10"
  })[severity] || "border-muted text-muted";

  const getCategoryIcon = (category) => {
    const icons = {
      phishing: Target,
      malware: AlertTriangle,
      network: Globe,
      breach: Shield,
      authentication: Zap
    };
    return icons[category] || Activity;
  };

  return (
    <div className="min-h-screen bg-void grid-pattern" data-testid="threat-dashboard-page">
      <div className="border-b border-border bg-void/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="icon" onClick={() => navigate('/')} className="text-muted-foreground hover:text-cyan">
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <div>
              <h1 className="font-heading text-xl font-bold text-white flex items-center gap-2">
                <Activity className="w-5 h-5 text-neon-green animate-pulse" />
                Live Threat Dashboard
              </h1>
              <p className="text-xs text-muted-foreground font-mono">Real-time threat intelligence feed</p>
            </div>
          </div>
          <div className="flex items-center gap-4">
            <label className="flex items-center gap-2 text-xs text-muted-foreground">
              <input
                type="checkbox"
                checked={autoRefresh}
                onChange={(e) => setAutoRefresh(e.target.checked)}
                className="accent-neon-green"
              />
              Auto-refresh
            </label>
            <Button variant="outline" size="sm" onClick={fetchFeed} className="border-cyan text-cyan">
              <RefreshCw className="w-4 h-4 mr-2" />
              Refresh
            </Button>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 py-6">
        {/* Stats */}
        {stats && (
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-6">
            <div className="bg-surface border border-border p-4">
              <div className="flex items-center gap-2 mb-2">
                <AlertTriangle className="w-4 h-4 text-neon-red" />
                <span className="text-xs text-muted-foreground">24H THREATS</span>
              </div>
              <p className="font-heading text-2xl font-bold text-white">{stats.total_threats_24h?.toLocaleString()}</p>
            </div>
            
            <div className="bg-surface border border-border p-4">
              <div className="flex items-center gap-2 mb-2">
                <Zap className="w-4 h-4 text-neon-yellow" />
                <span className="text-xs text-muted-foreground">CRITICAL</span>
              </div>
              <p className="font-heading text-2xl font-bold text-neon-yellow">{stats.critical_alerts}</p>
            </div>
            
            <div className="bg-surface border border-border p-4">
              <div className="flex items-center gap-2 mb-2">
                <Shield className="w-4 h-4 text-neon-green" />
                <span className="text-xs text-muted-foreground">BLOCKED</span>
              </div>
              <p className="font-heading text-2xl font-bold text-neon-green">{stats.blocked_attacks}</p>
            </div>
            
            <div className="bg-surface border border-border p-4">
              <div className="flex items-center gap-2 mb-2">
                <Target className="w-4 h-4 text-purple" />
                <span className="text-xs text-muted-foreground">CAMPAIGNS</span>
              </div>
              <p className="font-heading text-2xl font-bold text-purple">{stats.active_campaigns}</p>
            </div>
            
            <div className="bg-surface border border-border p-4">
              <div className="flex items-center gap-2 mb-2">
                <TrendingUp className="w-4 h-4 text-cyan" />
                <span className="text-xs text-muted-foreground">TREND</span>
              </div>
              <Badge className={stats.trend === "INCREASING" ? "bg-neon-red/20 text-neon-red" : "bg-neon-green/20 text-neon-green"}>
                {stats.trend}
              </Badge>
            </div>
          </div>
        )}

        {/* Live Feed */}
        <div className="bg-surface border border-border">
          <div className="p-4 border-b border-border flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="w-2 h-2 bg-neon-green rounded-full animate-pulse"></div>
              <span className="font-heading text-sm font-bold text-white">LIVE THREAT FEED</span>
            </div>
            <span className="text-xs text-muted-foreground font-mono">
              <Clock className="w-3 h-3 inline mr-1" />
              Updated: {new Date().toLocaleTimeString()}
            </span>
          </div>
          
          <ScrollArea className="h-[500px]">
            <div className="p-4 space-y-2 font-mono text-sm">
              {feed.map((threat, idx) => {
                const Icon = getCategoryIcon(threat.category);
                return (
                  <div 
                    key={threat.id}
                    className={`p-3 border-l-2 ${
                      threat.severity === 'CRITICAL' ? 'border-l-neon-red bg-neon-red/5' :
                      threat.severity === 'HIGH' ? 'border-l-orange-500 bg-orange-500/5' :
                      'border-l-neon-yellow bg-neon-yellow/5'
                    } animate-fadeIn`}
                    style={{ animationDelay: `${idx * 50}ms` }}
                  >
                    <div className="flex items-start justify-between">
                      <div className="flex items-start gap-3">
                        <Icon className={`w-4 h-4 mt-0.5 ${
                          threat.severity === 'CRITICAL' ? 'text-neon-red' :
                          threat.severity === 'HIGH' ? 'text-orange-500' :
                          'text-neon-yellow'
                        }`} />
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="text-white font-bold">{threat.type}</span>
                            <Badge variant="outline" className={getSeverityColor(threat.severity)}>
                              {threat.severity}
                            </Badge>
                          </div>
                          <p className="text-xs text-muted-foreground mt-1">{threat.description}</p>
                          <div className="flex items-center gap-4 mt-2 text-[10px] text-muted-foreground">
                            <span><Globe className="w-3 h-3 inline mr-1" />{threat.region}</span>
                            <span><Target className="w-3 h-3 inline mr-1" />{threat.target_sector}</span>
                            <span>{threat.indicators} indicators</span>
                          </div>
                        </div>
                      </div>
                      <span className="text-[10px] text-muted-foreground whitespace-nowrap">
                        {new Date(threat.timestamp).toLocaleTimeString()}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </ScrollArea>
        </div>
      </div>
    </div>
  );
}
