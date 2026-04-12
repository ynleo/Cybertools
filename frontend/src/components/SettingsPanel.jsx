import { X, Shield, Palette, Eye, Bell, Cpu, Lock } from "lucide-react";
import { Button } from "./ui/button";
import { Switch } from "./ui/switch";
import { ScrollArea } from "./ui/scroll-area";

const MODES = [
  { id: "beginner", label: "Beginner", desc: "Limited tools — ideal for learning basics", color: "border-neon-green text-neon-green" },
  { id: "learning", label: "Learning", desc: "Guided mode with explanations enabled", color: "border-cyan text-cyan" },
  { id: "lab", label: "Lab Mode", desc: "Full simulation access — all tools available", color: "border-neon-yellow text-neon-yellow" },
  { id: "expert", label: "Expert", desc: "Advanced UI — compact layout, no restrictions", color: "border-neon-red text-neon-red" },
];

export default function SettingsPanel({ settings, onUpdate, onClose }) {
  return (
    <div className="fixed inset-0 z-50 flex justify-end" data-testid="settings-panel">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />
      <div className="relative w-full max-w-md bg-void border-l border-border h-full flex flex-col">
        <div className="p-4 border-b border-border flex items-center justify-between">
          <h2 className="font-heading text-base font-bold text-white">Settings</h2>
          <Button variant="ghost" size="icon" onClick={onClose} className="text-muted-foreground hover:text-white" data-testid="close-settings">
            <X className="w-4 h-4" />
          </Button>
        </div>

        <ScrollArea className="flex-1">
          <div className="p-4 space-y-6">
            {/* Mode Control */}
            <section>
              <div className="flex items-center gap-2 mb-3">
                <Cpu className="w-4 h-4 text-cyan" />
                <h3 className="text-xs font-heading font-bold text-white uppercase tracking-wider">Mode Control</h3>
              </div>
              <div className="space-y-2">
                {MODES.map(m => (
                  <button
                    key={m.id}
                    onClick={() => onUpdate({ mode: m.id })}
                    className={`w-full p-3 border text-left transition-all ${settings.mode === m.id ? m.color + ' bg-white/5' : 'border-border text-muted-foreground hover:border-white/20'}`}
                    data-testid={`mode-${m.id}`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-heading font-semibold">{m.label}</span>
                      {settings.mode === m.id && <div className="w-2 h-2 rounded-full bg-current" />}
                    </div>
                    <p className="text-[10px] mt-0.5 opacity-70">{m.desc}</p>
                  </button>
                ))}
              </div>
            </section>

            {/* Safety & Ethics */}
            <section>
              <div className="flex items-center gap-2 mb-3">
                <Shield className="w-4 h-4 text-neon-green" />
                <h3 className="text-xs font-heading font-bold text-white uppercase tracking-wider">Safety & Ethics</h3>
              </div>
              <div className="space-y-3">
                <div className="flex items-center justify-between p-3 border border-border">
                  <div>
                    <p className="text-xs text-white font-mono">Safe Simulation Only</p>
                    <p className="text-[10px] text-muted-foreground">All results are simulated</p>
                  </div>
                  <Switch checked={settings.safe_simulation} onCheckedChange={(v) => onUpdate({ safe_simulation: v })} className="data-[state=checked]:bg-neon-green" data-testid="safe-sim-toggle" />
                </div>
                <div className="flex items-center justify-between p-3 border border-border">
                  <div>
                    <p className="text-xs text-white font-mono">Ethical Confirmation</p>
                    <p className="text-[10px] text-muted-foreground">Confirm before sensitive tools</p>
                  </div>
                  <Switch checked={settings.ethical_confirmation} onCheckedChange={(v) => onUpdate({ ethical_confirmation: v })} className="data-[state=checked]:bg-neon-green" data-testid="ethical-toggle" />
                </div>
                <div className="flex items-center justify-between p-3 border border-border">
                  <div>
                    <p className="text-xs text-white font-mono">Audit Logging</p>
                    <p className="text-[10px] text-muted-foreground">Record all actions</p>
                  </div>
                  <Switch checked={settings.audit_logging !== false} onCheckedChange={(v) => onUpdate({ audit_logging: v })} className="data-[state=checked]:bg-cyan" data-testid="audit-toggle" />
                </div>
              </div>
            </section>

            {/* Tool Categories */}
            <section>
              <div className="flex items-center gap-2 mb-3">
                <Lock className="w-4 h-4 text-purple" />
                <h3 className="text-xs font-heading font-bold text-white uppercase tracking-wider">Tool Categories</h3>
              </div>
              <div className="space-y-2">
                {[
                  { id: "osint", label: "Reconnaissance (OSINT)", color: "data-[state=checked]:bg-cyan" },
                  { id: "exploitation", label: "Security Testing Lab", color: "data-[state=checked]:bg-purple" },
                  { id: "stress", label: "Network Stress Simulation", color: "data-[state=checked]:bg-neon-red" },
                  { id: "phishing", label: "Threat Awareness Lab", color: "data-[state=checked]:bg-neon-yellow" },
                  { id: "advanced", label: "Advanced Security Systems", color: "data-[state=checked]:bg-neon-green" },
                ].map(cat => (
                  <div key={cat.id} className="flex items-center justify-between p-2 border border-border">
                    <span className="text-xs text-white font-mono">{cat.label}</span>
                    <Switch
                      checked={settings.enabled_categories?.[cat.id] !== false}
                      onCheckedChange={(v) => onUpdate({ enabled_categories: { ...settings.enabled_categories, [cat.id]: v } })}
                      className={cat.color}
                      data-testid={`cat-toggle-${cat.id}`}
                    />
                  </div>
                ))}
              </div>
            </section>

            {/* UI Preferences */}
            <section>
              <div className="flex items-center gap-2 mb-3">
                <Palette className="w-4 h-4 text-neon-yellow" />
                <h3 className="text-xs font-heading font-bold text-white uppercase tracking-wider">UI Preferences</h3>
              </div>
              <div className="space-y-3">
                <div className="flex items-center justify-between p-3 border border-border">
                  <div>
                    <p className="text-xs text-white font-mono">Compact View</p>
                    <p className="text-[10px] text-muted-foreground">Smaller tool cards</p>
                  </div>
                  <Switch checked={settings.compact_view} onCheckedChange={(v) => onUpdate({ compact_view: v })} className="data-[state=checked]:bg-cyan" data-testid="compact-toggle" />
                </div>
                <div>
                  <p className="text-xs text-white font-mono mb-2">Animation Intensity</p>
                  <div className="flex gap-2">
                    {["low", "medium", "high"].map(level => (
                      <button
                        key={level}
                        onClick={() => onUpdate({ animation_intensity: level })}
                        className={`flex-1 py-1.5 text-[10px] font-mono border transition-all ${settings.animation_intensity === level ? 'border-cyan text-cyan bg-cyan/10' : 'border-border text-muted-foreground hover:border-white/20'}`}
                        data-testid={`anim-${level}`}
                      >
                        {level.toUpperCase()}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </section>

            {/* Notification Preferences */}
            <section>
              <div className="flex items-center gap-2 mb-3">
                <Bell className="w-4 h-4 text-cyan" />
                <h3 className="text-xs font-heading font-bold text-white uppercase tracking-wider">Notifications</h3>
              </div>
              <div className="space-y-2">
                {[
                  { id: "tool_alerts", label: "Tool Execution Alerts" },
                  { id: "learning_tips", label: "Learning Tips" },
                  { id: "risk_warnings", label: "Risk Warnings" },
                  { id: "activity_summary", label: "Activity Summary" },
                ].map(n => (
                  <div key={n.id} className="flex items-center justify-between p-2 border border-border">
                    <span className="text-xs text-muted-foreground font-mono">{n.label}</span>
                    <Switch
                      checked={settings.notification_prefs?.[n.id] !== false}
                      onCheckedChange={(v) => onUpdate({ notification_prefs: { ...settings.notification_prefs, [n.id]: v } })}
                      className="data-[state=checked]:bg-cyan"
                    />
                  </div>
                ))}
              </div>
            </section>
          </div>
        </ScrollArea>
      </div>
    </div>
  );
}
