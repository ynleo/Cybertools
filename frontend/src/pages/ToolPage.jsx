import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { 
  ArrowLeft, 
  Play, 
  Copy, 
  Download, 
  Clock, 
  CheckCircle, 
  XCircle,
  AlertTriangle,
  Terminal,
  Loader2,
  ExternalLink,
  ShieldAlert,
  ShieldCheck,
  HelpCircle,
  Search
} from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Textarea } from "../components/ui/textarea";
import { ScrollArea } from "../components/ui/scroll-area";
import { Badge } from "../components/ui/badge";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const toolPlaceholders = {
  "username-search": "Enter username (e.g., johndoe)",
  "email-lookup": "Enter email (e.g., user@example.com)",
  "phone-lookup": "Enter phone number (e.g., +1234567890)",
  "ip-lookup": "Enter IP address (e.g., 8.8.8.8)",
  "whois-lookup": "Enter domain (e.g., example.com)",
  "dns-lookup": "Enter domain (e.g., google.com)",
  "subdomain-enum": "Enter domain (e.g., example.com)",
  "http-headers": "Enter URL (e.g., https://example.com)",
  "tech-detect": "Enter URL (e.g., https://example.com)",
  "port-scan": "Enter host/IP (e.g., scanme.nmap.org)",
  "reverse-dns": "Enter IP address (e.g., 8.8.8.8)",
  "mac-lookup": "Enter MAC address (e.g., 00:1A:2B:3C:4D:5E)",
  "email-breach": "Enter email (e.g., user@example.com)",
  "metadata-extractor": "Enter URL (e.g., https://example.com)",
  "ssl-info": "Enter domain (e.g., google.com)",
  "wayback": "Enter URL (e.g., https://example.com)",
  "robots-sitemap": "Enter domain (e.g., https://example.com)",
  "google-dorks": "Enter domain (e.g., example.com)",
  "link-extractor": "Enter URL (e.g., https://example.com)",
  "traceroute": "Enter host (e.g., google.com)",
  "asn-lookup": "Enter IP address (e.g., 8.8.8.8)",
  "hash-lookup": "Enter hash value",
  "cve-search": "Enter keyword (e.g., apache, wordpress)",
  "banner-grab": "Enter host:port (e.g., example.com:80)",
  "ping-sweep": "Enter base IP (e.g., 192.168.1.1)",
  "sqli-test": "Enter URL with parameter (e.g., https://example.com/page?id=1)",
  "xss-scan": "Enter URL (e.g., https://example.com)",
  "dir-bruteforce": "Enter URL (e.g., https://example.com)",
  "cors-scan": "Enter URL (e.g., https://example.com)",
  "open-redirect": "Enter URL (e.g., https://example.com/redirect?url=)",
  "lfi-test": "Enter URL (e.g., https://example.com/page?file=)",
  "jwt-analyzer": "Enter JWT token",
  "payload-encoder": "Enter payload text",
  "reverse-shell": "Enter IP:PORT (e.g., 10.0.0.1:4444)",
  "clickjacking": "Enter URL (e.g., https://example.com)",
  "stress-simulate": "Enter target URL",
  "homoglyph": "Enter domain (e.g., google.com)",
  "typosquat": "Enter domain (e.g., google.com)",
  "email-header": "Paste email headers here..."
};

export default function ToolPage() {
  const { toolId } = useParams();
  const navigate = useNavigate();
  const [target, setTarget] = useState("");
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [history, setHistory] = useState([]);
  const [toolInfo, setToolInfo] = useState(null);

  useEffect(() => {
    fetchToolInfo();
  }, [toolId]);

  const fetchToolInfo = async () => {
    try {
      const response = await axios.get(`${API}/tools/list`);
      const allTools = Object.values(response.data).flat();
      const tool = allTools.find(t => t.id === toolId);
      setToolInfo(tool);
    } catch (error) {
      console.error("Error fetching tool info:", error);
    }
  };

  const runTool = async () => {
    if (!target.trim()) {
      toast.error("Please enter a target");
      return;
    }

    setLoading(true);
    setResults(null);

    try {
      const response = await axios.post(`${API}/tools/${toolId}`, {
        target: target.trim(),
        options: {}
      });
      
      setResults(response.data);
      setHistory(prev => [response.data, ...prev.slice(0, 9)]);
      toast.success("Scan completed!");
    } catch (error) {
      console.error("Error running tool:", error);
      toast.error(error.response?.data?.detail || "Tool execution failed");
      setResults({ status: "error", results: { error: error.message } });
    } finally {
      setLoading(false);
    }
  };

  const copyResults = () => {
    if (results) {
      navigator.clipboard.writeText(JSON.stringify(results.results, null, 2));
      toast.success("Results copied to clipboard!");
    }
  };

  const downloadResults = () => {
    if (results) {
      const blob = new Blob([JSON.stringify(results, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${toolId}-${Date.now()}.json`;
      a.click();
      URL.revokeObjectURL(url);
      toast.success("Results downloaded!");
    }
  };

  const formatResults = (data, indent = 0) => {
    if (typeof data !== 'object' || data === null) {
      if (typeof data === 'boolean') {
        return <span className={data ? "text-neon-green" : "text-neon-red"}>{String(data)}</span>;
      }
      if (typeof data === 'string' && (data.startsWith('http') || data.includes('://'))) {
        return <a href={data} target="_blank" rel="noopener noreferrer" className="text-cyan hover:underline">{data}</a>;
      }
      return <span className="text-white">{String(data)}</span>;
    }

    if (Array.isArray(data)) {
      if (data.length === 0) return <span className="text-muted-foreground">[]</span>;
      return (
        <div className="ml-4">
          {data.map((item, idx) => (
            <div key={idx} className="flex">
              <span className="text-purple mr-2">[{idx}]</span>
              {formatResults(item, indent + 1)}
            </div>
          ))}
        </div>
      );
    }

    return (
      <div className="ml-4">
        {Object.entries(data).map(([key, value]) => (
          <div key={key} className="flex flex-wrap">
            <span className="text-cyan mr-2">{key}:</span>
            {formatResults(value, indent + 1)}
          </div>
        ))}
      </div>
    );
  };

  const isLongInput = toolId === "email-header" || toolId === "jwt-analyzer";

  // ── Specialized renderer for username-search OSINT results ──
  const renderUsernameResults = (data) => {
    if (!data || !data.platforms) return null;
    const { username, total_platforms, found_count, not_found_count, unknown_count = 0, platforms } = data;

    const getConfidenceColor = (c) => {
      if (c >= 0.8) return "bg-neon-green";
      if (c >= 0.5) return "bg-cyan";
      if (c >= 0.3) return "bg-neon-yellow";
      return "bg-neon-red";
    };

    const getConfidenceLabel = (c) => {
      if (c >= 0.8) return "HIGH";
      if (c >= 0.5) return "MEDIUM";
      if (c >= 0.3) return "LOW";
      return "UNCERTAIN";
    };

    const getStatusIcon = (entry) => {
      if (entry.found === true && entry.confidence >= 0.7) return <ShieldCheck className="w-4 h-4 text-neon-green" />;
      if (entry.found === true) return <ShieldAlert className="w-4 h-4 text-neon-yellow" />;
      if (entry.found === "unknown") return <HelpCircle className="w-4 h-4 text-purple" />;
      return <XCircle className="w-4 h-4 text-neon-red" />;
    };

    const getFoundLabel = (found) => {
      if (found === true) return "FOUND";
      if (found === "unknown") return "UNCERTAIN";
      return "NOT FOUND";
    };

    const getFoundBadgeClass = (found) => {
      if (found === true) return "border-neon-green/60 text-neon-green";
      if (found === "unknown") return "border-purple/60 text-purple";
      return "border-muted-foreground/30 text-muted-foreground";
    };

    const getCardBorderClass = (found) => {
      if (found === true) return "border-neon-green/30 bg-neon-green/5 hover:border-neon-green/60";
      if (found === "unknown") return "border-purple/30 bg-purple/5 hover:border-purple/60";
      return "border-border bg-void hover:border-border";
    };

    return (
      <div data-testid="username-results">
        {/* Summary bar */}
        <div className="mb-5 p-4 border border-cyan/30 bg-cyan/5" data-testid="username-summary">
          <div className="flex items-center gap-3 mb-3">
            <Search className="w-5 h-5 text-cyan" />
            <span className="font-heading text-base font-bold text-white">
              OSINT SCAN: <span className="text-cyan">@{username}</span>
            </span>
          </div>
          <div className={`grid gap-3 text-center ${unknown_count > 0 ? 'grid-cols-4' : 'grid-cols-3'}`}>
            <div className="p-2 border border-border bg-void">
              <div className="text-lg font-heading font-bold text-white">{total_platforms}</div>
              <div className="text-[10px] text-muted-foreground font-mono">PLATFORMS</div>
            </div>
            <div className="p-2 border border-neon-green/40 bg-neon-green/5">
              <div className="text-lg font-heading font-bold text-neon-green">{found_count}</div>
              <div className="text-[10px] text-neon-green/70 font-mono">FOUND</div>
            </div>
            <div className="p-2 border border-neon-red/40 bg-neon-red/5">
              <div className="text-lg font-heading font-bold text-neon-red">{not_found_count}</div>
              <div className="text-[10px] text-neon-red/70 font-mono">NOT FOUND</div>
            </div>
            {unknown_count > 0 && (
              <div className="p-2 border border-purple/40 bg-purple/5">
                <div className="text-lg font-heading font-bold text-purple">{unknown_count}</div>
                <div className="text-[10px] text-purple/70 font-mono">UNCERTAIN</div>
              </div>
            )}
          </div>
        </div>

        {/* Platform results list */}
        <div className="space-y-2">
          {platforms.map((entry, idx) => (
            <div
              key={idx}
              data-testid={`platform-row-${entry.platform.toLowerCase().replace(/[\s\/]+/g, '-')}`}
              className={`p-3 border transition-all ${getCardBorderClass(entry.found)}`}
            >
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-2">
                  {getStatusIcon(entry)}
                  <span className="font-heading text-sm font-bold text-white">
                    {entry.platform}
                  </span>
                  <Badge
                    variant="outline"
                    className={`text-[10px] px-1.5 py-0 ${getFoundBadgeClass(entry.found)}`}
                    data-testid={`badge-${entry.platform.toLowerCase().replace(/[\s\/]+/g, '-')}`}
                  >
                    {getFoundLabel(entry.found)}
                  </Badge>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-[10px] font-mono text-muted-foreground">
                    HTTP {entry.status}
                  </span>
                  <a
                    href={entry.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-cyan hover:text-white transition-colors"
                  >
                    <ExternalLink className="w-3.5 h-3.5" />
                  </a>
                </div>
              </div>

              {/* Confidence bar */}
              <div className="flex items-center gap-2 mb-1.5">
                <span className="text-[10px] text-muted-foreground font-mono w-20 shrink-0">
                  CONFIDENCE
                </span>
                <div className="flex-1 h-1.5 bg-void border border-border overflow-hidden">
                  <div
                    className={`h-full ${getConfidenceColor(entry.confidence)} transition-all duration-700`}
                    style={{ width: `${Math.round(entry.confidence * 100)}%` }}
                  />
                </div>
                <span className={`text-[10px] font-mono font-bold w-14 text-right ${
                  entry.confidence >= 0.7 ? "text-neon-green" :
                  entry.confidence >= 0.4 ? "text-neon-yellow" : "text-neon-red"
                }`}>
                  {getConfidenceLabel(entry.confidence)}
                </span>
              </div>

              {/* Reason */}
              <p className="text-[11px] text-muted-foreground font-mono leading-relaxed">
                {entry.reason}
              </p>

              {/* Final URL (if different from original) */}
              {entry.final_url && entry.final_url !== entry.url && (
                <p className="text-[10px] text-cyan/60 font-mono mt-1 truncate">
                  Final URL: {entry.final_url}
                </p>
              )}
            </div>
          ))}
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-void grid-pattern">
      {/* Header */}
      <div className="border-b border-border bg-void/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 py-4 flex items-center justify-between">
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
              <h1 className="font-heading text-xl font-bold text-white" data-testid="tool-title">
                {toolInfo?.name || toolId.replace(/-/g, ' ').toUpperCase()}
              </h1>
              <p className="text-xs text-muted-foreground font-mono">
                {toolInfo?.description || "Security tool"}
              </p>
            </div>
          </div>
          <Badge variant="outline" className="border-cyan text-cyan">
            {toolInfo?.category || "TOOL"}
          </Badge>
        </div>
      </div>

      <div className="max-w-6xl mx-auto px-4 py-6">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Input Panel */}
          <div className="lg:col-span-1">
            <div className="border border-border bg-surface p-4" data-testid="input-panel">
              <div className="flex items-center gap-2 mb-4">
                <Terminal className="w-4 h-4 text-cyan" />
                <span className="font-heading text-sm font-bold text-white">INPUT</span>
              </div>

              {isLongInput ? (
                <Textarea
                  value={target}
                  onChange={(e) => setTarget(e.target.value)}
                  placeholder={toolPlaceholders[toolId] || "Enter target..."}
                  className="bg-void border-border text-white font-mono text-sm h-32 mb-4"
                  data-testid="target-input"
                />
              ) : (
                <Input
                  value={target}
                  onChange={(e) => setTarget(e.target.value)}
                  placeholder={toolPlaceholders[toolId] || "Enter target..."}
                  className="bg-void border-border text-white font-mono text-sm mb-4"
                  onKeyDown={(e) => e.key === 'Enter' && runTool()}
                  data-testid="target-input"
                />
              )}

              <Button 
                onClick={runTool}
                disabled={loading}
                className="w-full btn-cyber"
                data-testid="run-button"
              >
                {loading ? (
                  <>
                    <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                    SCANNING...
                  </>
                ) : (
                  <>
                    <Play className="w-4 h-4 mr-2" />
                    EXECUTE
                  </>
                )}
              </Button>

              {/* Warning for exploitation tools */}
              {['sqli-test', 'xss-scan', 'lfi-test', 'reverse-shell', 'stress-simulate'].includes(toolId) && (
                <div className="mt-4 p-3 bg-neon-yellow/10 border border-neon-yellow/30">
                  <div className="flex items-start gap-2">
                    <AlertTriangle className="w-4 h-4 text-neon-yellow flex-shrink-0 mt-0.5" />
                    <p className="text-xs text-neon-yellow font-mono">
                      EDUCATIONAL ONLY. Only use on systems you own or have explicit permission to test.
                    </p>
                  </div>
                </div>
              )}
            </div>

            {/* History */}
            {history.length > 0 && (
              <div className="border border-border bg-surface p-4 mt-4" data-testid="history-panel">
                <div className="flex items-center gap-2 mb-3">
                  <Clock className="w-4 h-4 text-purple" />
                  <span className="font-heading text-sm font-bold text-white">HISTORY</span>
                </div>
                <div className="space-y-2">
                  {history.slice(0, 5).map((item, idx) => (
                    <button
                      key={idx}
                      onClick={() => setResults(item)}
                      className="w-full text-left p-2 bg-void border border-border hover:border-cyan/50 transition-colors"
                    >
                      <p className="text-xs text-cyan font-mono truncate">{item.target}</p>
                      <p className="text-[10px] text-muted-foreground">{new Date(item.timestamp).toLocaleString()}</p>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Results Panel */}
          <div className="lg:col-span-2">
            <div className="border border-border bg-surface h-full min-h-[500px] flex flex-col" data-testid="results-panel">
              <div className="flex items-center justify-between p-4 border-b border-border">
                <div className="flex items-center gap-2">
                  <Terminal className="w-4 h-4 text-neon-green" />
                  <span className="font-heading text-sm font-bold text-white">OUTPUT</span>
                  {results && (
                    <Badge 
                      variant="outline" 
                      className={results.status === 'completed' ? 'border-neon-green text-neon-green' : 'border-neon-red text-neon-red'}
                    >
                      {results.status === 'completed' ? (
                        <><CheckCircle className="w-3 h-3 mr-1" /> SUCCESS</>
                      ) : (
                        <><XCircle className="w-3 h-3 mr-1" /> ERROR</>
                      )}
                    </Badge>
                  )}
                </div>
                {results && (
                  <div className="flex gap-2">
                    <Button 
                      variant="ghost" 
                      size="icon" 
                      onClick={copyResults}
                      className="text-muted-foreground hover:text-cyan h-8 w-8"
                      data-testid="copy-button"
                    >
                      <Copy className="w-4 h-4" />
                    </Button>
                    <Button 
                      variant="ghost" 
                      size="icon" 
                      onClick={downloadResults}
                      className="text-muted-foreground hover:text-cyan h-8 w-8"
                      data-testid="download-button"
                    >
                      <Download className="w-4 h-4" />
                    </Button>
                  </div>
                )}
              </div>

              <ScrollArea className="flex-1 p-4">
                {loading ? (
                  <div className="flex flex-col items-center justify-center h-64">
                    <div className="relative">
                      <div className="w-16 h-16 border-2 border-cyan/30 rounded-full"></div>
                      <div className="absolute inset-0 w-16 h-16 border-2 border-cyan border-t-transparent rounded-full animate-spin"></div>
                    </div>
                    <p className="mt-4 text-cyan font-mono text-sm animate-pulse">SCANNING TARGET...</p>
                  </div>
                ) : results ? (
                  <div className="terminal-output text-sm">
                    <div className="mb-4 pb-4 border-b border-border">
                      <div className="flex items-center gap-2 text-muted-foreground">
                        <span className="text-cyan">$</span>
                        <span>{toolId}</span>
                        <span className="text-purple">{results.target}</span>
                      </div>
                      <div className="text-[10px] text-muted-foreground mt-1">
                        Executed at {new Date(results.timestamp).toLocaleString()}
                      </div>
                    </div>
                    {toolId === "username-search" && results.results?.platforms
                      ? renderUsernameResults(results.results)
                      : formatResults(results.results)
                    }
                  </div>
                ) : (
                  <div className="flex flex-col items-center justify-center h-64 text-center">
                    <Terminal className="w-12 h-12 text-muted-foreground mb-4" />
                    <p className="text-muted-foreground font-mono text-sm">
                      Enter a target and click EXECUTE to run the tool
                    </p>
                    <p className="text-muted-foreground/50 font-mono text-xs mt-2">
                      Results will appear here
                    </p>
                  </div>
                )}
              </ScrollArea>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
