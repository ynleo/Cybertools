import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { 
  ArrowLeft, BookOpen, ChevronDown, ChevronRight, Shield, Lock, 
  Terminal, Globe, Wifi, Server, Eye, FileCode, Zap, CheckCircle,
  Award, BarChart3, Target, Brain
} from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { ScrollArea } from "../components/ui/scroll-area";
import { Badge } from "../components/ui/badge";
import { getToolStats } from "../utils/statsTracker";

const PROJECTS = [
  {
    id: "p1",
    title: "Network Packet Analyzer",
    category: "Network Security",
    difficulty: "Intermediate",
    icon: Wifi,
    color: "cyan",
    description: "Build a tool that captures and analyzes network packets in real-time, identifying protocols, source/destination IPs, and potential anomalies.",
    objectives: [
      "Understand TCP/IP stack and protocol layers",
      "Implement packet capture using raw sockets or pcap",
      "Parse headers for Ethernet, IP, TCP, UDP, ICMP",
      "Detect anomalies like port scanning or malformed packets",
      "Display results in a real-time dashboard"
    ],
    tools: ["Wireshark concepts", "Python scapy", "Protocol analysis"],
    estimatedHours: 20
  },
  {
    id: "p2",
    title: "Vulnerability Scanner",
    category: "Penetration Testing",
    difficulty: "Intermediate",
    icon: Shield,
    color: "purple",
    description: "Create an automated vulnerability scanner that checks target systems for known CVEs, misconfigurations, and common security weaknesses.",
    objectives: [
      "Query NVD/CVE databases for known vulnerabilities",
      "Implement service fingerprinting and version detection",
      "Check for default credentials and misconfigurations",
      "Generate structured vulnerability reports with CVSS scores",
      "Prioritize findings by severity"
    ],
    tools: ["NVD API", "Banner grabbing", "CVE databases"],
    estimatedHours: 25
  },
  {
    id: "p3",
    title: "Password Strength Analyzer",
    category: "Cryptography",
    difficulty: "Beginner",
    icon: Lock,
    color: "neon-green",
    description: "Develop a comprehensive password strength analyzer that evaluates passwords against multiple criteria and provides actionable improvement suggestions.",
    objectives: [
      "Check against common password dictionaries",
      "Calculate entropy and brute-force time estimates",
      "Detect patterns, keyboard walks, and leet speak",
      "Implement zxcvbn-style scoring algorithm",
      "Provide specific strengthening recommendations"
    ],
    tools: ["Hash functions", "Entropy calculation", "Dictionary attacks"],
    estimatedHours: 10
  },
  {
    id: "p4",
    title: "Intrusion Detection System (IDS)",
    category: "Network Security",
    difficulty: "Advanced",
    icon: Eye,
    color: "neon-red",
    description: "Build a signature-based and anomaly-based IDS that monitors network traffic and alerts on suspicious activity patterns.",
    objectives: [
      "Implement signature-based detection with rule matching",
      "Build anomaly detection using baseline traffic profiles",
      "Create alerting system with severity classifications",
      "Log and visualize detected threats over time",
      "Reduce false positive rates with tuning strategies"
    ],
    tools: ["Snort rules", "Traffic analysis", "Pattern matching"],
    estimatedHours: 30
  },
  {
    id: "p5",
    title: "Web Application Firewall (WAF)",
    category: "Web Security",
    difficulty: "Advanced",
    icon: Globe,
    color: "cyan",
    description: "Create a web application firewall that inspects HTTP traffic and blocks common web attacks like SQLi, XSS, and CSRF.",
    objectives: [
      "Parse and inspect HTTP requests and responses",
      "Implement rule-based filtering for OWASP Top 10",
      "Detect and block SQL injection patterns",
      "Prevent XSS with input sanitization rules",
      "Create whitelisting and blacklisting capabilities"
    ],
    tools: ["HTTP parsing", "Regex patterns", "ModSecurity concepts"],
    estimatedHours: 28
  },
  {
    id: "p6",
    title: "Secure File Encryption Tool",
    category: "Cryptography",
    difficulty: "Intermediate",
    icon: FileCode,
    color: "neon-yellow",
    description: "Build a file encryption/decryption tool supporting multiple algorithms with key management and integrity verification.",
    objectives: [
      "Implement AES-256, ChaCha20, and RSA encryption",
      "Build secure key derivation from passwords (PBKDF2/Argon2)",
      "Add file integrity checks with HMAC",
      "Support encrypted file containers",
      "Implement secure key storage and management"
    ],
    tools: ["AES", "RSA", "Key derivation functions"],
    estimatedHours: 18
  },
  {
    id: "p7",
    title: "Phishing Detection Engine",
    category: "Threat Intelligence",
    difficulty: "Intermediate",
    icon: Shield,
    color: "neon-red",
    description: "Develop an engine that analyzes URLs, emails, and web pages to detect phishing attempts using heuristics and ML indicators.",
    objectives: [
      "Analyze URL structure for phishing indicators",
      "Check domain age, registration info, and SSL certificates",
      "Detect homoglyph and typosquatting attacks",
      "Inspect email headers for spoofing indicators",
      "Score phishing probability with weighted heuristics"
    ],
    tools: ["URL analysis", "WHOIS", "SSL inspection"],
    estimatedHours: 22
  },
  {
    id: "p8",
    title: "Log Analysis & SIEM Dashboard",
    category: "SOC Operations",
    difficulty: "Advanced",
    icon: BarChart3,
    color: "purple",
    description: "Build a Security Information and Event Management dashboard that aggregates, correlates, and visualizes security logs from multiple sources.",
    objectives: [
      "Parse and normalize logs from different formats",
      "Implement correlation rules for event detection",
      "Build real-time alerting on suspicious patterns",
      "Create dashboard visualizations for security metrics",
      "Implement log retention and search capabilities"
    ],
    tools: ["Log parsing", "Elasticsearch concepts", "Correlation rules"],
    estimatedHours: 35
  },
  {
    id: "p9",
    title: "DNS Security Analyzer",
    category: "Network Security",
    difficulty: "Intermediate",
    icon: Server,
    color: "cyan",
    description: "Create a tool that audits DNS configurations for security issues including zone transfers, DNSSEC validation, and DNS tunneling detection.",
    objectives: [
      "Query and validate DNS record types (A, AAAA, MX, TXT, etc.)",
      "Check for zone transfer vulnerabilities",
      "Validate DNSSEC implementation",
      "Detect potential DNS tunneling patterns",
      "Audit SPF, DKIM, and DMARC records"
    ],
    tools: ["DNS protocol", "DNSSEC", "Email authentication"],
    estimatedHours: 16
  },
  {
    id: "p10",
    title: "Malware Behavior Simulator",
    category: "Malware Analysis",
    difficulty: "Advanced",
    icon: Terminal,
    color: "neon-red",
    description: "Build an educational sandbox that simulates common malware behaviors (file operations, registry changes, network callbacks) in a safe environment.",
    objectives: [
      "Simulate file system manipulation patterns",
      "Model registry modification behaviors",
      "Create mock C2 communication patterns",
      "Implement behavior-based detection signatures",
      "Visualize attack chains and kill chain stages"
    ],
    tools: ["Sandbox concepts", "MITRE ATT&CK", "Behavioral analysis"],
    estimatedHours: 32
  },
  {
    id: "p11",
    title: "OAuth Security Tester",
    category: "Web Security",
    difficulty: "Intermediate",
    icon: Lock,
    color: "neon-yellow",
    description: "Develop a tool that tests OAuth 2.0 implementations for common vulnerabilities like CSRF, token leakage, and redirect manipulation.",
    objectives: [
      "Understand OAuth 2.0 flows and grant types",
      "Test for authorization code interception",
      "Check redirect URI validation weaknesses",
      "Detect token leakage through referrer headers",
      "Validate state parameter CSRF protection"
    ],
    tools: ["OAuth 2.0", "JWT analysis", "CSRF detection"],
    estimatedHours: 20
  },
  {
    id: "p12",
    title: "Certificate Transparency Monitor",
    category: "Threat Intelligence",
    difficulty: "Intermediate",
    icon: Shield,
    color: "neon-green",
    description: "Build a monitoring tool that watches Certificate Transparency logs for newly issued certificates related to target domains.",
    objectives: [
      "Query CT log servers for certificate data",
      "Monitor for subdomain discovery via certificates",
      "Detect potential domain impersonation",
      "Alert on unauthorized certificate issuance",
      "Track certificate lifecycle and expiration"
    ],
    tools: ["CT logs", "X.509 certificates", "Domain monitoring"],
    estimatedHours: 15
  },
  {
    id: "p13",
    title: "API Security Scanner",
    category: "Web Security",
    difficulty: "Intermediate",
    icon: Zap,
    color: "purple",
    description: "Create an automated scanner that tests REST APIs for authentication bypass, injection flaws, rate limiting issues, and data exposure.",
    objectives: [
      "Enumerate API endpoints through documentation and fuzzing",
      "Test authentication and authorization controls",
      "Check for IDOR and data exposure vulnerabilities",
      "Verify rate limiting and input validation",
      "Generate API security assessment reports"
    ],
    tools: ["REST API testing", "Fuzzing", "Auth testing"],
    estimatedHours: 24
  },
  {
    id: "p14",
    title: "Steganography Toolkit",
    category: "Cryptography",
    difficulty: "Intermediate",
    icon: Eye,
    color: "cyan",
    description: "Build tools for hiding and detecting hidden data within images, audio files, and other media using various steganographic techniques.",
    objectives: [
      "Implement LSB steganography for images",
      "Build audio steganography using spectral methods",
      "Create detection tools for steganalysis",
      "Support multiple file format embeddings",
      "Implement capacity and quality metrics"
    ],
    tools: ["Image processing", "Bit manipulation", "Steganalysis"],
    estimatedHours: 20
  },
  {
    id: "p15",
    title: "Threat Intelligence Feed Aggregator",
    category: "Threat Intelligence",
    difficulty: "Intermediate",
    icon: Globe,
    color: "neon-yellow",
    description: "Develop a platform that aggregates threat intelligence from multiple open sources, correlates IOCs, and provides actionable alerts.",
    objectives: [
      "Integrate with open threat intelligence feeds (OTX, MISP)",
      "Parse and normalize IOCs (IPs, domains, hashes, URLs)",
      "Implement IOC correlation and deduplication",
      "Score threat severity based on multiple sources",
      "Create alerting for matching IOCs in your environment"
    ],
    tools: ["STIX/TAXII", "IOC matching", "Feed aggregation"],
    estimatedHours: 26
  },
  {
    id: "p16",
    title: "Wireless Network Auditor",
    category: "Network Security",
    difficulty: "Advanced",
    icon: Wifi,
    color: "neon-red",
    description: "Create an educational tool that audits wireless network security, checks encryption strength, and identifies rogue access points.",
    objectives: [
      "Scan and enumerate wireless networks",
      "Audit encryption protocols (WEP, WPA, WPA2, WPA3)",
      "Detect rogue access points and evil twins",
      "Check for WPS vulnerabilities",
      "Generate wireless security assessment reports"
    ],
    tools: ["802.11 protocols", "Wireless security", "RF analysis"],
    estimatedHours: 28
  },
  {
    id: "p17",
    title: "Container Security Scanner",
    category: "DevSecOps",
    difficulty: "Intermediate",
    icon: Server,
    color: "purple",
    description: "Build a scanner that analyzes Docker images and container configurations for security vulnerabilities, misconfigurations, and compliance issues.",
    objectives: [
      "Parse and analyze Dockerfiles for best practices",
      "Scan image layers for known CVEs",
      "Check container runtime configurations",
      "Audit Kubernetes manifests for security policies",
      "Generate compliance reports (CIS benchmarks)"
    ],
    tools: ["Docker security", "CVE scanning", "CIS benchmarks"],
    estimatedHours: 22
  },
  {
    id: "p18",
    title: "Social Engineering Awareness Platform",
    category: "Human Security",
    difficulty: "Beginner",
    icon: Brain,
    color: "neon-green",
    description: "Create an interactive training platform that educates users about social engineering tactics through simulated scenarios and quizzes.",
    objectives: [
      "Design realistic phishing email simulations",
      "Create pretexting and vishing scenario walkthroughs",
      "Build interactive quizzes with instant feedback",
      "Track user awareness scores over time",
      "Generate personalized training recommendations"
    ],
    tools: ["Scenario design", "Gamification", "Awareness metrics"],
    estimatedHours: 18
  },
  {
    id: "p19",
    title: "Incident Response Playbook Engine",
    category: "SOC Operations",
    difficulty: "Advanced",
    icon: FileCode,
    color: "neon-yellow",
    description: "Build a system that automates incident response workflows with customizable playbooks, escalation paths, and evidence collection.",
    objectives: [
      "Design playbook templates for common incident types",
      "Implement automated evidence collection steps",
      "Create escalation logic based on severity",
      "Track incident timeline and chain of custody",
      "Generate post-incident reports and lessons learned"
    ],
    tools: ["NIST framework", "Playbook automation", "Evidence handling"],
    estimatedHours: 30
  },
  {
    id: "p20",
    title: "Dark Web Monitor",
    category: "Threat Intelligence",
    difficulty: "Intermediate",
    icon: Eye,
    color: "neon-red",
    description: "Create a monitoring tool that simulates checking dark web sources for leaked credentials, data breaches, and mentions of target organizations.",
    objectives: [
      "Simulate dark web data source monitoring",
      "Implement credential leak detection algorithms",
      "Match breach data against target email domains",
      "Score exposure severity and recommend actions",
      "Generate executive-level exposure reports"
    ],
    tools: ["OSINT techniques", "Breach databases", "Data matching"],
    estimatedHours: 20
  },
  {
    id: "p21",
    title: "Blockchain Transaction Analyzer",
    category: "Digital Forensics",
    difficulty: "Intermediate",
    icon: Terminal,
    color: "cyan",
    description: "Build a tool that analyzes blockchain transactions to trace fund flows, identify wallet clusters, and detect suspicious patterns.",
    objectives: [
      "Query blockchain APIs for transaction data",
      "Implement transaction graph visualization",
      "Detect mixing and tumbling patterns",
      "Identify wallet address clustering",
      "Flag transactions matching known threat actors"
    ],
    tools: ["Blockchain APIs", "Graph analysis", "Pattern detection"],
    estimatedHours: 24
  },
  {
    id: "p22",
    title: "Memory Forensics Toolkit",
    category: "Digital Forensics",
    difficulty: "Advanced",
    icon: Server,
    color: "purple",
    description: "Develop educational tools that demonstrate memory forensics concepts including process analysis, rootkit detection, and artifact extraction.",
    objectives: [
      "Parse simulated memory dump structures",
      "Identify running processes and loaded modules",
      "Detect hidden processes and rootkit indicators",
      "Extract network connections from memory",
      "Recover strings, credentials, and encryption keys"
    ],
    tools: ["Volatility concepts", "Memory structures", "Artifact extraction"],
    estimatedHours: 32
  },
  {
    id: "p23",
    title: "Zero Trust Architecture Simulator",
    category: "Network Security",
    difficulty: "Advanced",
    icon: Shield,
    color: "neon-green",
    description: "Build a simulator that demonstrates Zero Trust principles including micro-segmentation, continuous verification, and least-privilege access.",
    objectives: [
      "Model network micro-segmentation policies",
      "Implement continuous identity verification flows",
      "Demonstrate least-privilege access controls",
      "Simulate lateral movement prevention",
      "Visualize trust boundaries and access decisions"
    ],
    tools: ["Zero Trust model", "Policy engines", "Access control"],
    estimatedHours: 26
  },
  {
    id: "p24",
    title: "Compliance Audit Automation",
    category: "GRC",
    difficulty: "Intermediate",
    icon: FileCode,
    color: "neon-yellow",
    description: "Create an automated compliance checker that audits systems against security frameworks like NIST, ISO 27001, SOC 2, and PCI DSS.",
    objectives: [
      "Map security controls to compliance requirements",
      "Implement automated evidence collection checks",
      "Generate compliance gap analysis reports",
      "Track remediation progress and deadlines",
      "Create executive compliance dashboards"
    ],
    tools: ["NIST CSF", "ISO 27001", "PCI DSS controls"],
    estimatedHours: 24
  },
  {
    id: "p25",
    title: "Red Team / Blue Team Simulator",
    category: "SOC Operations",
    difficulty: "Advanced",
    icon: Target,
    color: "neon-red",
    description: "Build an interactive platform that simulates red team attacks and blue team defenses with scoring, enabling users to practice both offensive and defensive cybersecurity skills.",
    objectives: [
      "Design attack scenarios with MITRE ATT&CK mapping",
      "Implement defensive detection and response actions",
      "Create scoring system for both teams",
      "Simulate realistic attack chains and kill chains",
      "Generate after-action reports with lessons learned"
    ],
    tools: ["MITRE ATT&CK", "Kill chain", "Purple teaming"],
    estimatedHours: 35
  }
];

const CATEGORIES = [...new Set(PROJECTS.map(p => p.category))];

const DIFFICULTY_CONFIG = {
  "Beginner": { color: "text-neon-green", border: "border-neon-green/40", bg: "bg-neon-green/10" },
  "Intermediate": { color: "text-neon-yellow", border: "border-neon-yellow/40", bg: "bg-neon-yellow/10" },
  "Advanced": { color: "text-neon-red", border: "border-neon-red/40", bg: "bg-neon-red/10" }
};

export default function LearningLabsPage() {
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [filterCategory, setFilterCategory] = useState("all");
  const [filterDifficulty, setFilterDifficulty] = useState("all");
  const [expandedProject, setExpandedProject] = useState(null);
  const [completedProjects, setCompletedProjects] = useState(() => {
    try {
      const saved = localStorage.getItem("yn_completed_projects");
      return saved ? JSON.parse(saved) : [];
    } catch { return []; }
  });

  const stats = getToolStats();
  const totalHours = PROJECTS.reduce((sum, p) => sum + p.estimatedHours, 0);
  const completedHours = PROJECTS.filter(p => completedProjects.includes(p.id)).reduce((sum, p) => sum + p.estimatedHours, 0);

  const toggleComplete = (projectId) => {
    setCompletedProjects(prev => {
      const next = prev.includes(projectId) 
        ? prev.filter(id => id !== projectId) 
        : [...prev, projectId];
      localStorage.setItem("yn_completed_projects", JSON.stringify(next));
      return next;
    });
  };

  const filtered = PROJECTS.filter(p => {
    if (filterCategory !== "all" && p.category !== filterCategory) return false;
    if (filterDifficulty !== "all" && p.difficulty !== filterDifficulty) return false;
    if (search) {
      const q = search.toLowerCase();
      return p.title.toLowerCase().includes(q) || p.description.toLowerCase().includes(q) || p.category.toLowerCase().includes(q);
    }
    return true;
  });

  return (
    <div className="min-h-screen bg-void grid-pattern" data-testid="learning-labs-page">
      {/* Header */}
      <div className="border-b border-border bg-void/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="icon" onClick={() => navigate('/')} className="text-muted-foreground hover:text-cyan" data-testid="back-button">
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <div>
              <h1 className="font-heading text-xl font-bold text-white" data-testid="page-title">LEARNING LABS</h1>
              <p className="text-xs text-muted-foreground font-mono">25 INTERMEDIATE-LEVEL CYBERSECURITY PROJECTS</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <Badge variant="outline" className="border-neon-green text-neon-green" data-testid="completed-badge">
              <CheckCircle className="w-3 h-3 mr-1" />
              {completedProjects.length}/{PROJECTS.length}
            </Badge>
            <Badge variant="outline" className="border-cyan text-cyan">
              <Award className="w-3 h-3 mr-1" />
              {completedHours}/{totalHours}h
            </Badge>
          </div>
        </div>
      </div>

      <ScrollArea className="flex-1">
        <div className="max-w-7xl mx-auto px-4 py-6">
          {/* Progress Overview */}
          <div className="mb-6 grid grid-cols-2 md:grid-cols-4 gap-3" data-testid="labs-overview">
            <div className="p-4 border border-cyan/30 bg-cyan/5">
              <div className="flex items-center gap-2 mb-2">
                <BookOpen className="w-4 h-4 text-cyan" />
                <span className="text-[10px] font-mono text-cyan uppercase">Total Projects</span>
              </div>
              <p className="font-heading text-lg font-bold text-white">{PROJECTS.length}</p>
            </div>
            <div className="p-4 border border-neon-green/30 bg-neon-green/5">
              <div className="flex items-center gap-2 mb-2">
                <CheckCircle className="w-4 h-4 text-neon-green" />
                <span className="text-[10px] font-mono text-neon-green uppercase">Completed</span>
              </div>
              <p className="font-heading text-lg font-bold text-neon-green">{completedProjects.length}</p>
            </div>
            <div className="p-4 border border-neon-yellow/30 bg-neon-yellow/5">
              <div className="flex items-center gap-2 mb-2">
                <Award className="w-4 h-4 text-neon-yellow" />
                <span className="text-[10px] font-mono text-neon-yellow uppercase">Hours Logged</span>
              </div>
              <p className="font-heading text-lg font-bold text-neon-yellow">{completedHours}<span className="text-muted-foreground text-sm">/{totalHours}</span></p>
            </div>
            <div className="p-4 border border-purple/30 bg-purple/5">
              <div className="flex items-center gap-2 mb-2">
                <BarChart3 className="w-4 h-4 text-purple" />
                <span className="text-[10px] font-mono text-purple uppercase">Lab Progress</span>
              </div>
              <div className="flex items-center gap-2">
                <div className="flex-1 h-2 bg-void border border-border overflow-hidden">
                  <div className="h-full bg-purple transition-all duration-1000" style={{ width: `${Math.round((completedProjects.length / PROJECTS.length) * 100)}%` }} />
                </div>
                <span className="text-xs font-mono text-purple font-bold">{Math.round((completedProjects.length / PROJECTS.length) * 100)}%</span>
              </div>
            </div>
          </div>

          {/* Filters */}
          <div className="mb-6 flex flex-col sm:flex-row gap-3" data-testid="labs-filters">
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search projects..."
              className="bg-void border-border text-white font-mono text-sm sm:max-w-xs"
              data-testid="search-input"
            />
            <select
              value={filterCategory}
              onChange={(e) => setFilterCategory(e.target.value)}
              className="px-3 py-2 bg-void border border-border text-white font-mono text-sm cursor-pointer"
              data-testid="category-filter"
            >
              <option value="all">ALL CATEGORIES</option>
              {CATEGORIES.map(cat => <option key={cat} value={cat}>{cat.toUpperCase()}</option>)}
            </select>
            <select
              value={filterDifficulty}
              onChange={(e) => setFilterDifficulty(e.target.value)}
              className="px-3 py-2 bg-void border border-border text-white font-mono text-sm cursor-pointer"
              data-testid="difficulty-filter"
            >
              <option value="all">ALL DIFFICULTIES</option>
              <option value="Beginner">BEGINNER</option>
              <option value="Intermediate">INTERMEDIATE</option>
              <option value="Advanced">ADVANCED</option>
            </select>
          </div>

          {/* Project Cards */}
          <div className="space-y-3" data-testid="projects-list">
            {filtered.map((project) => {
              const isExpanded = expandedProject === project.id;
              const isCompleted = completedProjects.includes(project.id);
              const Icon = project.icon;
              const diffConfig = DIFFICULTY_CONFIG[project.difficulty];
              
              return (
                <div
                  key={project.id}
                  className={`border transition-all ${isCompleted ? 'border-neon-green/30 bg-neon-green/5' : 'border-border bg-surface hover:border-cyan/30'}`}
                  data-testid={`project-card-${project.id}`}
                >
                  {/* Card Header */}
                  <button
                    onClick={() => setExpandedProject(isExpanded ? null : project.id)}
                    className="w-full text-left p-4 flex items-center gap-4"
                    data-testid={`toggle-project-${project.id}`}
                  >
                    <div className={`w-10 h-10 border border-${project.color}/40 bg-${project.color}/10 flex items-center justify-center flex-shrink-0`}>
                      <Icon className={`w-5 h-5 text-${project.color}`} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <h3 className="font-heading text-sm font-bold text-white">{project.title}</h3>
                        {isCompleted && <CheckCircle className="w-4 h-4 text-neon-green flex-shrink-0" />}
                      </div>
                      <p className="text-[11px] text-muted-foreground font-mono mt-0.5 truncate">{project.description}</p>
                    </div>
                    <div className="flex items-center gap-2 flex-shrink-0">
                      <Badge variant="outline" className="text-[10px] border-muted-foreground/30 text-muted-foreground hidden sm:flex">
                        {project.category}
                      </Badge>
                      <Badge variant="outline" className={`text-[10px] ${diffConfig.border} ${diffConfig.color}`}>
                        {project.difficulty}
                      </Badge>
                      <span className="text-[10px] font-mono text-muted-foreground hidden md:inline">{project.estimatedHours}h</span>
                      {isExpanded ? <ChevronDown className="w-4 h-4 text-muted-foreground" /> : <ChevronRight className="w-4 h-4 text-muted-foreground" />}
                    </div>
                  </button>

                  {/* Expanded Content */}
                  {isExpanded && (
                    <div className="px-4 pb-4 border-t border-border pt-4" data-testid={`project-details-${project.id}`}>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        {/* Objectives */}
                        <div>
                          <h4 className="text-[10px] font-mono text-cyan uppercase tracking-wider mb-2 font-bold">Learning Objectives</h4>
                          <ul className="space-y-1.5">
                            {project.objectives.map((obj, idx) => (
                              <li key={idx} className="flex items-start gap-2 text-xs text-white/80">
                                <span className="text-cyan font-mono mt-0.5">{String(idx + 1).padStart(2, '0')}</span>
                                <span>{obj}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                        {/* Info Panel */}
                        <div className="space-y-3">
                          <div>
                            <h4 className="text-[10px] font-mono text-purple uppercase tracking-wider mb-2 font-bold">Tools & Concepts</h4>
                            <div className="flex flex-wrap gap-1.5">
                              {project.tools.map((tool, idx) => (
                                <span key={idx} className="px-2 py-0.5 bg-void border border-border text-[11px] text-white/70 font-mono">{tool}</span>
                              ))}
                            </div>
                          </div>
                          <div className="p-3 border border-border bg-void">
                            <div className="flex items-center justify-between mb-2">
                              <span className="text-[10px] font-mono text-muted-foreground">ESTIMATED TIME</span>
                              <span className="text-sm font-heading font-bold text-white">{project.estimatedHours} hours</span>
                            </div>
                            <div className="flex items-center justify-between">
                              <span className="text-[10px] font-mono text-muted-foreground">DIFFICULTY</span>
                              <span className={`text-sm font-heading font-bold ${diffConfig.color}`}>{project.difficulty.toUpperCase()}</span>
                            </div>
                          </div>
                          <Button
                            onClick={() => toggleComplete(project.id)}
                            className={`w-full ${isCompleted ? 'bg-neon-green/20 text-neon-green border border-neon-green/40 hover:bg-neon-green/10' : 'btn-cyber'}`}
                            data-testid={`complete-btn-${project.id}`}
                          >
                            {isCompleted ? (
                              <><CheckCircle className="w-4 h-4 mr-2" /> COMPLETED</>
                            ) : (
                              <><Target className="w-4 h-4 mr-2" /> MARK COMPLETE</>
                            )}
                          </Button>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}

            {filtered.length === 0 && (
              <div className="text-center py-16">
                <BookOpen className="w-12 h-12 text-muted-foreground mx-auto mb-4" />
                <p className="text-muted-foreground font-mono text-sm">No projects match your filters</p>
              </div>
            )}
          </div>

          <div className="mt-8 pt-4 border-t border-border text-center">
            <p className="text-[10px] text-muted-foreground font-mono">
              ARGUS LEARNING LABS // INTERMEDIATE CYBERSECURITY CURRICULUM // EDUCATIONAL PURPOSES ONLY
            </p>
          </div>
        </div>
      </ScrollArea>
    </div>
  );
}
