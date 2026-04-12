import { useState, useEffect, useRef, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowLeft, Activity, Globe, Shield, AlertTriangle,
  Zap, Target, Clock, Radio, Wifi, WifiOff
} from "lucide-react";
import { Button } from "../components/ui/button";
import { ScrollArea } from "../components/ui/scroll-area";
import { Badge } from "../components/ui/badge";

const WS_URL = process.env.REACT_APP_BACKEND_URL?.replace('https://', 'wss://').replace('http://', 'ws://');

export default function ThreatDashboardPage() {
  const navigate = useNavigate();
  const [events, setEvents] = useState([]);
  const [connected, setConnected] = useState(false);
  const [riskScore, setRiskScore] = useState(0);
  const [systemStatus, setSystemStatus] = useState("SAFE");
  const [counters, setCounters] = useState({ critical: 0, high: 0, medium: 0, low: 0, total: 0 });
  const [paused, setPaused] = useState(false);
  const wsRef = useRef(null);
  const pausedRef = useRef(false);

  const connectWs = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;
    const ws = new WebSocket(`${WS_URL}/api/ws/threat-feed`);
    ws.onopen = () => setConnected(true);
    ws.onclose = () => {
      setConnected(false);
      setTimeout(connectWs, 3000);
    };
    ws.onerror = () => ws.close();
    ws.onmessage = (e) => {
      if (pausedRef.current) return;
      try {
        const threat = JSON.parse(e.data);
        setEvents(prev => [threat, ...prev].slice(0, 50));
        setRiskScore(threat.risk_score);
        setSystemStatus(threat.system_status);
        setCounters(prev => ({
          ...prev,
          total: prev.total + 1,
          [threat.severity.toLowerCase()]: (prev[threat.severity.toLowerCase()] || 0) + 1
        }));
      } catch (err) { /* silent */ }
    };
    wsRef.current = ws;
  }, []);

  useEffect(() => {
    connectWs();
    return () => { if (wsRef.current) wsRef.current.close(); };
  }, [connectWs]);

  useEffect(() => { pausedRef.current = paused; }, [paused]);

  const severityColor = (s) => ({
    CRITICAL: "border-neon-red text-neon-red bg-neon-red/10",
    HIGH: "border-orange-500 text-orange-500 bg-orange-500/10",
    MEDIUM: "border-neon-yellow text-neon-yellow bg-neon-yellow/10",
    LOW: "border-cyan text-cyan bg-cyan/10"
  })[s] || "border-border text-muted-foreground";

  const statusColor = systemStatus === "CRITICAL" ? "text-neon-red" : systemStatus === "WARNING" ? "text-neon-yellow" : "text-neon-green";
  const riskBarColor = riskScore >= 70 ? "bg-neon-red" : riskScore >= 40 ? "bg-neon-yellow" : "bg-neon-green";

  return (
    <div className="min-h-screen bg-void grid-pattern" data-testid="threat-dashboard-page">
      <div className="border-b border-border bg-void/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="icon" onClick={() => navigate('/')} className="text-muted-foreground hover:text-cyan" data-testid="back-btn">
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <div>
              <h1 className="font-heading text-lg font-bold text-white flex items-center gap-2">
                <Activity className="w-5 h-5 text-neon-green animate-pulse" />
                Live Threat Dashboard
              </h1>
              <p className="text-[10px] text-muted-foreground font-mono">REAL-TIME SOC SIMULATION // WEBSOCKET FEED</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-1.5">
              {connected ? <Wifi className="w-3.5 h-3.5 text-neon-green" /> : <WifiOff className="w-3.5 h-3.5 text-neon-red" />}
              <span className={`text-[10px] font-mono ${connected ? 'text-neon-green' : 'text-neon-red'}`}>
                {connected ? 'LIVE' : 'OFFLINE'}
              </span>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setPaused(!paused)}
              className={`text-xs h-7 ${paused ? 'border-neon-yellow text-neon-yellow' : 'border-cyan text-cyan'}`}
              data-testid="pause-btn"
            >
              {paused ? <><Radio className="w-3 h-3 mr-1" />RESUME</> : <><Radio className="w-3 h-3 mr-1 animate-pulse" />PAUSE</>}
            </Button>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 py-4">
        {/* Risk Score + Stats */}
        <div className="grid grid-cols-2 md:grid-cols-6 gap-3 mb-4">
          <div className="col-span-2 p-4 border border-border bg-surface" data-testid="risk-meter">
            <div className="flex items-center justify-between mb-2">
              <span className="text-[10px] font-mono text-muted-foreground uppercase">System Risk</span>
              <span className={`font-heading text-sm font-bold ${statusColor}`}>{systemStatus}</span>
            </div>
            <div className="flex items-center gap-3">
              <span className={`font-heading text-3xl font-black ${statusColor}`}>{riskScore}</span>
              <div className="flex-1">
                <div className="h-3 bg-void border border-border overflow-hidden">
                  <div className={`h-full ${riskBarColor} transition-all duration-500`} style={{ width: `${riskScore}%` }} />
                </div>
              </div>
            </div>
          </div>
          {[
            { label: "CRITICAL", count: counters.critical, icon: AlertTriangle, color: "text-neon-red" },
            { label: "HIGH", count: counters.high, icon: Zap, color: "text-orange-500" },
            { label: "MEDIUM", count: counters.medium, icon: Shield, color: "text-neon-yellow" },
            { label: "EVENTS", count: counters.total, icon: Activity, color: "text-cyan" },
          ].map(s => (
            <div key={s.label} className="p-3 border border-border bg-surface">
              <div className="flex items-center gap-1.5 mb-1">
                <s.icon className={`w-3 h-3 ${s.color}`} />
                <span className="text-[9px] font-mono text-muted-foreground">{s.label}</span>
              </div>
              <p className={`font-heading text-xl font-bold ${s.color}`}>{s.count}</p>
            </div>
          ))}
        </div>

        {/* Live Feed */}
        <div className="border border-border bg-surface">
          <div className="p-3 border-b border-border flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className={`w-2 h-2 rounded-full ${connected && !paused ? 'bg-neon-green animate-pulse' : 'bg-muted-foreground'}`} />
              <span className="font-heading text-xs font-bold text-white">THREAT INTELLIGENCE FEED</span>
              <span className="text-[9px] text-muted-foreground font-mono">({events.length} events)</span>
            </div>
            <div className="flex items-center gap-2">
              <Clock className="w-3 h-3 text-muted-foreground" />
              <span className="text-[10px] text-muted-foreground font-mono">{new Date().toLocaleTimeString()}</span>
            </div>
          </div>

          <ScrollArea className="h-[500px]" data-testid="threat-feed">
            <div className="p-3 space-y-1.5">
              {events.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-40 text-muted-foreground">
                  <Radio className="w-8 h-8 mb-2 animate-pulse" />
                  <p className="text-xs font-mono">Connecting to threat feed...</p>
                </div>
              ) : events.map((t, i) => (
                <div
                  key={t.id + i}
                  className={`p-3 border-l-2 transition-all ${
                    t.severity === 'CRITICAL' ? 'border-l-neon-red bg-neon-red/5' :
                    t.severity === 'HIGH' ? 'border-l-orange-500 bg-orange-500/5' :
                    t.severity === 'MEDIUM' ? 'border-l-neon-yellow bg-neon-yellow/5' :
                    'border-l-cyan bg-cyan/5'
                  }`}
                  data-testid={`threat-event-${i}`}
                  style={i === 0 ? { animation: 'fadeIn 0.3s ease-in' } : {}}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="text-xs text-white font-bold">{t.type}</span>
                        <Badge variant="outline" className={`text-[9px] px-1.5 py-0 ${severityColor(t.severity)}`}>{t.severity}</Badge>
                      </div>
                      <p className="text-[11px] text-muted-foreground mt-0.5">{t.description}</p>
                      <div className="flex items-center gap-3 mt-1.5 text-[9px] text-muted-foreground font-mono flex-wrap">
                        <span><Globe className="w-2.5 h-2.5 inline mr-0.5" />{t.region}</span>
                        <span><Target className="w-2.5 h-2.5 inline mr-0.5" />{t.target_sector}</span>
                        <span>IP: {t.source_ip}</span>
                        <span>{t.indicators} IOCs</span>
                      </div>
                    </div>
                    <span className="text-[9px] text-muted-foreground font-mono whitespace-nowrap flex-shrink-0">
                      {new Date(t.timestamp).toLocaleTimeString()}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </ScrollArea>
        </div>

        <div className="mt-4 text-center">
          <p className="text-[9px] text-muted-foreground font-mono">SIMULATED THREAT INTELLIGENCE — NO REAL ATTACKS OR MONITORING</p>
        </div>
      </div>
    </div>
  );
}
