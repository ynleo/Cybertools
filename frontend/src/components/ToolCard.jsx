import {
  User, AtSign, Phone, Globe, FileText, Server,
  GitBranch, Code, Cpu, Radio, RefreshCw, Wifi,
  AlertTriangle, FileSearch, Lock, Archive, FileCode,
  Search, Link, Navigation, Database, Hash, Shield,
  Terminal, Activity, Folder, Key, Edit, Layers,
  ExternalLink, File, Zap, Type, Edit3, Mail, ScanSearch,
  Bug, UserX, Bot, Monitor, Brain, FileWarning
} from "lucide-react";

const iconMap = {
  user: User, at: AtSign, phone: Phone, globe: Globe, "file-text": FileText,
  server: Server, "git-branch": GitBranch, code: Code, cpu: Cpu, radio: Radio,
  "refresh-cw": RefreshCw, wifi: Wifi, "alert-triangle": AlertTriangle,
  "file-search": FileSearch, lock: Lock, archive: Archive, "file-code": FileCode,
  search: Search, link: Link, navigation: Navigation, database: Database,
  hash: Hash, shield: Shield, terminal: Terminal, activity: Activity,
  folder: Folder, key: Key, edit: Edit, layers: Layers,
  "external-link": ExternalLink, file: File, zap: Zap, type: Type,
  "edit-3": Edit3, mail: Mail, "scan-search": ScanSearch, bug: Bug,
  "user-x": UserX, bot: Bot, monitor: Monitor, brain: Brain, "file-scan": FileWarning,
};

const categoryColors = {
  osint: { border: "border-cyan/30", hoverBorder: "hover:border-cyan", text: "text-cyan", bg: "bg-cyan/10" },
  exploitation: { border: "border-purple/30", hoverBorder: "hover:border-purple", text: "text-purple", bg: "bg-purple/10" },
  stress: { border: "border-neon-red/30", hoverBorder: "hover:border-neon-red", text: "text-neon-red", bg: "bg-neon-red/10" },
  phishing: { border: "border-neon-yellow/30", hoverBorder: "hover:border-neon-yellow", text: "text-neon-yellow", bg: "bg-neon-yellow/10" },
  advanced: { border: "border-neon-green/30", hoverBorder: "hover:border-neon-green", text: "text-neon-green", bg: "bg-neon-green/10" },
};

// Risk mapping per tool category
const RISK_LEVEL = {
  osint: "Low",
  exploitation: "Medium",
  stress: "High",
  phishing: "Medium",
  advanced: "Low",
};

const RISK_COLOR = {
  Low: "text-neon-green",
  Medium: "text-neon-yellow",
  High: "text-neon-red",
};

export default function ToolCard({ tool, category, index, onClick, compact, mode }) {
  const Icon = iconMap[tool.icon] || Terminal;
  const colors = categoryColors[category] || categoryColors.osint;
  const risk = RISK_LEVEL[category] || "Low";

  if (compact) {
    return (
      <button onClick={onClick} className={`w-full text-left p-3 bg-surface border ${colors.border} ${colors.hoverBorder} transition-all group`} data-testid={`tool-card-${tool.id}`}>
        <div className="flex items-center gap-2">
          <Icon className={`w-4 h-4 ${colors.text} flex-shrink-0`} />
          <span className="text-xs font-heading font-semibold text-white truncate group-hover:text-cyan transition-colors">{tool.name}</span>
          <span className={`text-[8px] font-mono ml-auto flex-shrink-0 ${RISK_COLOR[risk]}`}>{risk}</span>
        </div>
      </button>
    );
  }

  return (
    <button onClick={onClick} className={`tool-card w-full text-left p-4 bg-surface border ${colors.border} ${colors.hoverBorder} transition-all duration-300 group`} data-testid={`tool-card-${tool.id}`} style={{ animationDelay: `${index * 30}ms` }}>
      <div className="flex items-start gap-3">
        <div className={`w-9 h-9 ${colors.bg} flex items-center justify-center flex-shrink-0 border ${colors.border}`}>
          <Icon className={`w-4 h-4 ${colors.text}`} />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center justify-between">
            <span className={`text-[8px] font-mono ${RISK_COLOR[risk]}`}>RISK: {risk.toUpperCase()}</span>
          </div>
          <h3 className="font-heading text-sm font-semibold text-white mt-0.5 group-hover:text-cyan transition-colors truncate">{tool.name}</h3>
          <p className="text-[11px] text-muted-foreground mt-1 line-clamp-2">{tool.description}</p>
        </div>
      </div>
      <div className={`mt-3 pt-2 border-t ${colors.border} flex items-center justify-between opacity-0 group-hover:opacity-100 transition-opacity`}>
        <span className="text-[9px] font-mono text-muted-foreground">RUN IN SANDBOX</span>
        {mode === "learning" && <span className="text-[8px] font-mono text-cyan">EXPLAIN</span>}
        <div className={`w-1.5 h-1.5 ${colors.bg.replace('/10', '')} animate-pulse`} />
      </div>
    </button>
  );
}
