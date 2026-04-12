import { useState, useEffect } from "react";
import { X, Bell, CheckCircle, AlertTriangle, Info, BookOpen, Shield } from "lucide-react";
import { Button } from "./ui/button";
import { ScrollArea } from "./ui/scroll-area";
import axios from "axios";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const TYPE_CONFIG = {
  system: { icon: Shield, color: "text-cyan", label: "System" },
  learning: { icon: BookOpen, color: "text-neon-green", label: "Learning" },
  risk: { icon: AlertTriangle, color: "text-neon-yellow", label: "Warning" },
  tool: { icon: CheckCircle, color: "text-purple", label: "Tool" },
};

export default function NotificationsPanel({ onClose }) {
  const [notifications, setNotifications] = useState([]);
  const [unread, setUnread] = useState(0);

  useEffect(() => { fetchNotifications(); }, []);

  const fetchNotifications = async () => {
    try {
      const { data } = await axios.get(`${API}/notifications`, { withCredentials: true });
      setNotifications(data.notifications || []);
      setUnread(data.unread_count || 0);
    } catch (e) { /* silent */ }
  };

  const markAllRead = async () => {
    try {
      await axios.post(`${API}/notifications/read`, {}, { withCredentials: true });
      setNotifications(prev => prev.map(n => ({ ...n, read: true })));
      setUnread(0);
    } catch (e) { /* silent */ }
  };

  // If no notifications yet, show placeholder feed
  const displayNotifications = notifications.length > 0 ? notifications : [
    { type: "system", title: "Session Started", message: "Your security training session is active.", read: true, timestamp: new Date().toISOString() },
    { type: "learning", title: "Welcome to ARGUS Lite", message: "Try the Username Search tool to start your OSINT journey.", read: false, timestamp: new Date().toISOString() },
    { type: "risk", title: "Safety Mode Active", message: "All tools operate in simulated sandbox mode.", read: true, timestamp: new Date().toISOString() },
  ];

  return (
    <div className="fixed inset-0 z-50 flex justify-end" data-testid="notifications-panel">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />
      <div className="relative w-full max-w-sm bg-void border-l border-border h-full flex flex-col">
        <div className="p-4 border-b border-border flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Bell className="w-4 h-4 text-cyan" />
            <h2 className="font-heading text-base font-bold text-white">Intelligence Feed</h2>
            {unread > 0 && (
              <span className="px-1.5 py-0.5 bg-neon-red text-white text-[9px] font-mono">{unread}</span>
            )}
          </div>
          <div className="flex items-center gap-1">
            {unread > 0 && (
              <Button variant="ghost" size="sm" onClick={markAllRead} className="text-[10px] text-cyan hover:text-white h-7" data-testid="mark-all-read">
                Mark all read
              </Button>
            )}
            <Button variant="ghost" size="icon" onClick={onClose} className="text-muted-foreground hover:text-white h-8 w-8" data-testid="close-notifications">
              <X className="w-4 h-4" />
            </Button>
          </div>
        </div>

        <ScrollArea className="flex-1">
          <div className="p-2 space-y-1">
            {displayNotifications.map((n, i) => {
              const config = TYPE_CONFIG[n.type] || TYPE_CONFIG.system;
              const Icon = config.icon;
              return (
                <div
                  key={i}
                  className={`p-3 border transition-all ${n.read ? 'border-border bg-void' : 'border-cyan/30 bg-cyan/5'}`}
                  data-testid={`notification-${i}`}
                >
                  <div className="flex items-start gap-3">
                    <Icon className={`w-4 h-4 ${config.color} mt-0.5 flex-shrink-0`} />
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <span className={`text-[9px] font-mono ${config.color} uppercase`}>{config.label}</span>
                        {!n.read && <div className="w-1.5 h-1.5 bg-cyan rounded-full" />}
                      </div>
                      <p className="text-xs text-white font-semibold mt-0.5">{n.title}</p>
                      <p className="text-[11px] text-muted-foreground mt-0.5">{n.message}</p>
                      {n.timestamp && (
                        <p className="text-[9px] text-muted-foreground/50 font-mono mt-1">
                          {new Date(n.timestamp).toLocaleString()}
                        </p>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </ScrollArea>

        <div className="p-3 border-t border-border">
          <p className="text-[9px] text-muted-foreground font-mono text-center">
            SECURITY INTELLIGENCE FEED // SIMULATED ALERTS
          </p>
        </div>
      </div>
    </div>
  );
}
