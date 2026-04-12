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
  user: User,
  at: AtSign,
  phone: Phone,
  globe: Globe,
  "file-text": FileText,
  server: Server,
  "git-branch": GitBranch,
  code: Code,
  cpu: Cpu,
  radio: Radio,
  "refresh-cw": RefreshCw,
  wifi: Wifi,
  "alert-triangle": AlertTriangle,
  "file-search": FileSearch,
  lock: Lock,
  archive: Archive,
  "file-code": FileCode,
  search: Search,
  link: Link,
  navigation: Navigation,
  database: Database,
  hash: Hash,
  shield: Shield,
  terminal: Terminal,
  activity: Activity,
  folder: Folder,
  key: Key,
  edit: Edit,
  layers: Layers,
  "external-link": ExternalLink,
  file: File,
  zap: Zap,
  type: Type,
  "edit-3": Edit3,
  mail: Mail,
  "scan-search": ScanSearch,
  bug: Bug,
  "user-x": UserX,
  bot: Bot,
  monitor: Monitor,
  brain: Brain,
  "file-scan": FileWarning,
};

const categoryColors = {
  osint: { border: "border-cyan/30", hoverBorder: "hover:border-cyan", text: "text-cyan", bg: "bg-cyan/10" },
  exploitation: { border: "border-purple/30", hoverBorder: "hover:border-purple", text: "text-purple", bg: "bg-purple/10" },
  stress: { border: "border-neon-red/30", hoverBorder: "hover:border-neon-red", text: "text-neon-red", bg: "bg-neon-red/10" },
  phishing: { border: "border-neon-yellow/30", hoverBorder: "hover:border-neon-yellow", text: "text-neon-yellow", bg: "bg-neon-yellow/10" },
  advanced: { border: "border-neon-green/30", hoverBorder: "hover:border-neon-green", text: "text-neon-green", bg: "bg-neon-green/10" },
};

export default function ToolCard({ tool, category, index, onClick }) {
  const Icon = iconMap[tool.icon] || Terminal;
  const colors = categoryColors[category] || categoryColors.osint;
  
  return (
    <button
      onClick={onClick}
      className={`tool-card w-full text-left p-4 bg-surface border ${colors.border} ${colors.hoverBorder} transition-all duration-300 group`}
      data-testid={`tool-card-${tool.id}`}
      style={{ animationDelay: `${index * 50}ms` }}
    >
      <div className="flex items-start gap-3">
        <div className={`w-10 h-10 ${colors.bg} flex items-center justify-center flex-shrink-0 border ${colors.border} group-hover:${colors.border.replace('/30', '')}`}>
          <Icon className={`w-5 h-5 ${colors.text}`} />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-[10px] font-mono text-muted-foreground">
              #{String(index + 1).padStart(2, '0')}
            </span>
          </div>
          <h3 className="font-heading text-sm font-semibold text-white mt-1 group-hover:text-cyan transition-colors truncate">
            {tool.name}
          </h3>
          <p className="text-xs text-muted-foreground mt-1 line-clamp-2">
            {tool.description}
          </p>
        </div>
      </div>
      
      {/* Hover indicator */}
      <div className={`mt-3 pt-3 border-t ${colors.border} flex items-center justify-between opacity-0 group-hover:opacity-100 transition-opacity`}>
        <span className="text-[10px] font-mono text-muted-foreground uppercase">EXECUTE</span>
        <div className={`w-1.5 h-1.5 ${colors.bg.replace('/10', '')} animate-pulse`}></div>
      </div>
    </button>
  );
}
