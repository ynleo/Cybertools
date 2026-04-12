import { useState, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { updateToolStats } from "../utils/statsTracker";
import { 
  ArrowLeft, 
  Play, 
  Shield, 
  ShieldAlert, 
  ShieldCheck,
  ShieldX,
  AlertTriangle,
  CheckCircle,
  XCircle,
  Info,
  Link,
  Globe,
  Lock,
  Unlock,
  Search,
  ExternalLink,
  GitBranch,
  ArrowRight,
  Copy,
  Download,
  Loader2,
  ChevronDown,
  ChevronRight,
  Scan
} from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { ScrollArea } from "../components/ui/scroll-area";
import { Badge } from "../components/ui/badge";
import { Progress } from "../components/ui/progress";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "../components/ui/collapsible";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const scanStepIcons = {
  "Domain Structure Analysis": Globe,
  "Protocol Security Check": Lock,
  "Suspicious Pattern Detection": Search,
  "URL Shortener Detection": Link,
  "Redirect Chain Analysis": GitBranch,
  "Domain Reputation Check": Shield,
  "Query Parameter Analysis": Info
};

export default function DeepLinkScannerPage() {
  const navigate = useNavigate();
  const [url, setUrl] = useState("");
  const [scanning, setScanning] = useState(false);
  const [currentStep, setCurrentStep] = useState(-1);
  const [results, setResults] = useState(null);
  const [scanProgress, setScanProgress] = useState(0);
  const [expandedSections, setExpandedSections] = useState({});
  const scannerRef = useRef(null);

  const simulateScan = async () => {
    if (!url.trim()) {
      toast.error("Please enter a URL to scan");
      return;
    }

    setScanning(true);
    setResults(null);
    setCurrentStep(0);
    setScanProgress(0);

    // Simulate step-by-step scanning animation
    const steps = [
      "Domain Structure Analysis",
      "Protocol Security Check",
      "Suspicious Pattern Detection",
      "URL Shortener Detection",
      "Redirect Chain Analysis",
      "Domain Reputation Check",
      "Query Parameter Analysis"
    ];

    for (let i = 0; i < steps.length; i++) {
      setCurrentStep(i);
      setScanProgress(((i + 1) / steps.length) * 100);
      await new Promise(resolve => setTimeout(resolve, 600));
    }

    // Actually call the API
    try {
      const response = await axios.post(`${API}/tools/deep-link-scanner`, {
        target: url.trim(),
        options: {}
      }, { withCredentials: true });
      
      setResults(response.data.results);
      updateToolStats("deep-link-scanner");
      toast.success("Scan completed!");
    } catch (error) {
      console.error("Error scanning URL:", error);
      toast.error(error.response?.data?.detail || "Scan failed");
    } finally {
      setScanning(false);
      setCurrentStep(-1);
    }
  };

  const getTrustScoreColor = (score) => {
    if (score >= 80) return "text-neon-green";
    if (score >= 60) return "text-neon-yellow";
    if (score >= 40) return "text-orange-500";
    return "text-neon-red";
  };

  const getRiskBadge = (level) => {
    const colors = {
      LOW: "border-neon-green text-neon-green bg-neon-green/10",
      MEDIUM: "border-neon-yellow text-neon-yellow bg-neon-yellow/10",
      HIGH: "border-orange-500 text-orange-500 bg-orange-500/10",
      CRITICAL: "border-neon-red text-neon-red bg-neon-red/10 animate-pulse"
    };
    return colors[level] || colors.MEDIUM;
  };

  const getIndicatorIcon = (type) => {
    switch (type) {
      case "danger": return <XCircle className="w-4 h-4 text-neon-red" />;
      case "warning": return <AlertTriangle className="w-4 h-4 text-neon-yellow" />;
      case "info": return <Info className="w-4 h-4 text-cyan" />;
      default: return <CheckCircle className="w-4 h-4 text-neon-green" />;
    }
  };

  const copyResults = () => {
    if (results) {
      navigator.clipboard.writeText(JSON.stringify(results, null, 2));
      toast.success("Results copied to clipboard!");
    }
  };

  const toggleSection = (section) => {
    setExpandedSections(prev => ({ ...prev, [section]: !prev[section] }));
  };

  return (
    <div className="min-h-screen bg-void grid-pattern" data-testid="deep-link-scanner-page">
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
              <h1 className="font-heading text-xl font-bold text-white flex items-center gap-2">
                <Scan className="w-5 h-5 text-purple" />
                Deep Link Forensic Scanner
              </h1>
              <p className="text-xs text-muted-foreground font-mono">
                Advanced URL threat analysis & trust scoring
              </p>
            </div>
          </div>
          <Badge variant="outline" className="border-purple text-purple">
            FORENSIC
          </Badge>
        </div>
      </div>

      <div className="max-w-6xl mx-auto px-4 py-6">
        {/* Input Section */}
        <div className="bg-surface border border-border p-6 mb-6" data-testid="input-section">
          <div className="flex items-center gap-2 mb-4">
            <Link className="w-4 h-4 text-cyan" />
            <span className="font-heading text-sm font-bold text-white">TARGET URL</span>
          </div>
          
          <div className="flex gap-4">
            <div className="flex-1 relative">
              <Globe className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
              <Input
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="Enter URL to analyze (e.g., https://suspicious-site.com/login)"
                className="pl-10 bg-void border-border text-white font-mono text-sm h-12"
                onKeyDown={(e) => e.key === 'Enter' && simulateScan()}
                disabled={scanning}
                data-testid="url-input"
              />
            </div>
            <Button 
              onClick={simulateScan}
              disabled={scanning}
              className="btn-cyber h-12 px-8"
              data-testid="scan-button"
            >
              {scanning ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  SCANNING...
                </>
              ) : (
                <>
                  <Play className="w-4 h-4 mr-2" />
                  ANALYZE
                </>
              )}
            </Button>
          </div>

          {/* Scan Progress */}
          {scanning && (
            <div className="mt-6" data-testid="scan-progress">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs text-muted-foreground font-mono">SCANNING IN PROGRESS</span>
                <span className="text-xs text-cyan font-mono">{Math.round(scanProgress)}%</span>
              </div>
              <Progress value={scanProgress} className="h-2 bg-void" />
              
              {/* Scan Steps Animation */}
              <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                {[
                  "Domain Structure Analysis",
                  "Protocol Security Check",
                  "Suspicious Pattern Detection",
                  "URL Shortener Detection",
                  "Redirect Chain Analysis",
                  "Domain Reputation Check",
                  "Query Parameter Analysis"
                ].map((step, idx) => {
                  const Icon = scanStepIcons[step] || Search;
                  const isActive = idx === currentStep;
                  const isComplete = idx < currentStep;
                  
                  return (
                    <div 
                      key={idx}
                      className={`p-3 border transition-all duration-300 ${
                        isActive 
                          ? 'border-cyan bg-cyan/10 animate-pulse' 
                          : isComplete 
                            ? 'border-neon-green/50 bg-neon-green/5' 
                            : 'border-border bg-void/50'
                      }`}
                    >
                      <div className="flex items-center gap-2">
                        {isComplete ? (
                          <CheckCircle className="w-4 h-4 text-neon-green" />
                        ) : isActive ? (
                          <Loader2 className="w-4 h-4 text-cyan animate-spin" />
                        ) : (
                          <Icon className="w-4 h-4 text-muted-foreground" />
                        )}
                        <span className={`text-xs font-mono ${isActive ? 'text-cyan' : isComplete ? 'text-neon-green' : 'text-muted-foreground'}`}>
                          {step}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {/* Results Section */}
        {results && (
          <div className="space-y-6" ref={scannerRef}>
            {/* Trust Score & Risk Level */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {/* Trust Score */}
              <div className="bg-surface border border-border p-6 text-center" data-testid="trust-score">
                <div className="mb-4">
                  {results.trust_score >= 70 ? (
                    <ShieldCheck className={`w-16 h-16 mx-auto ${getTrustScoreColor(results.trust_score)}`} />
                  ) : results.trust_score >= 40 ? (
                    <ShieldAlert className={`w-16 h-16 mx-auto ${getTrustScoreColor(results.trust_score)}`} />
                  ) : (
                    <ShieldX className={`w-16 h-16 mx-auto ${getTrustScoreColor(results.trust_score)}`} />
                  )}
                </div>
                <div className={`font-heading text-5xl font-black ${getTrustScoreColor(results.trust_score)}`}>
                  {results.trust_score}
                </div>
                <div className="text-xs text-muted-foreground font-mono mt-2">TRUST SCORE</div>
              </div>

              {/* Risk Level */}
              <div className="bg-surface border border-border p-6 text-center" data-testid="risk-level">
                <Badge className={`text-lg px-6 py-2 ${getRiskBadge(results.risk_level)}`}>
                  {results.risk_level}
                </Badge>
                <div className="text-xs text-muted-foreground font-mono mt-4">RISK LEVEL</div>
                <div className="mt-4">
                  <Badge variant="outline" className={results.recommendation === "SAFE" ? "border-neon-green text-neon-green" : results.recommendation === "CAUTION" ? "border-neon-yellow text-neon-yellow" : "border-neon-red text-neon-red"}>
                    {results.recommendation}
                  </Badge>
                </div>
              </div>

              {/* Quick Stats */}
              <div className="bg-surface border border-border p-6" data-testid="quick-stats">
                <div className="space-y-3">
                  <div className="flex justify-between items-center">
                    <span className="text-xs text-muted-foreground font-mono">Indicators Found</span>
                    <span className="text-sm text-white font-mono">{results.indicators?.length || 0}</span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-xs text-muted-foreground font-mono">Redirects</span>
                    <span className="text-sm text-white font-mono">{results.redirect_analysis?.total_redirects || 0}</span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-xs text-muted-foreground font-mono">Protocol</span>
                    <span className={`text-sm font-mono ${results.protocol_analysis?.is_https ? 'text-neon-green' : 'text-neon-red'}`}>
                      {results.protocol_analysis?.scheme?.toUpperCase()}
                    </span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-xs text-muted-foreground font-mono">Shortened URL</span>
                    <span className={`text-sm font-mono ${results.shortener_analysis?.is_shortened ? 'text-neon-yellow' : 'text-neon-green'}`}>
                      {results.shortener_analysis?.is_shortened ? 'YES' : 'NO'}
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* URL Breakdown Tree */}
            <div className="bg-surface border border-border p-6" data-testid="url-tree">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <GitBranch className="w-4 h-4 text-cyan" />
                  <span className="font-heading text-sm font-bold text-white">URL BREAKDOWN</span>
                </div>
                <div className="flex gap-2">
                  <Button variant="ghost" size="sm" onClick={copyResults} className="text-muted-foreground hover:text-cyan">
                    <Copy className="w-4 h-4" />
                  </Button>
                </div>
              </div>
              
              <div className="bg-void p-4 border border-border font-mono text-sm">
                <div className="flex flex-wrap items-center gap-1">
                  <span className={`px-2 py-1 ${results.protocol_analysis?.is_https ? 'bg-neon-green/20 text-neon-green' : 'bg-neon-red/20 text-neon-red'}`}>
                    {results.url_tree?.protocol}://
                  </span>
                  {results.url_tree?.subdomain !== "(none)" && (
                    <>
                      <span className="px-2 py-1 bg-purple/20 text-purple">
                        {results.url_tree?.subdomain}
                      </span>
                      <span className="text-muted-foreground">.</span>
                    </>
                  )}
                  <span className="px-2 py-1 bg-cyan/20 text-cyan">
                    {results.url_tree?.domain}
                  </span>
                  <span className="px-2 py-1 bg-muted/20 text-muted-foreground">
                    {results.url_tree?.tld}
                  </span>
                  {results.url_tree?.path !== "/" && (
                    <span className="px-2 py-1 bg-neon-yellow/20 text-neon-yellow">
                      {results.url_tree?.path}
                    </span>
                  )}
                  {results.url_tree?.query !== "(none)" && (
                    <span className="px-2 py-1 bg-orange-500/20 text-orange-500">
                      ?{results.url_tree?.query}
                    </span>
                  )}
                </div>
                
                {/* Legend */}
                <div className="mt-4 pt-4 border-t border-border flex flex-wrap gap-4 text-[10px]">
                  <span className="flex items-center gap-1"><div className="w-2 h-2 bg-neon-green"></div> Protocol</span>
                  <span className="flex items-center gap-1"><div className="w-2 h-2 bg-purple"></div> Subdomain</span>
                  <span className="flex items-center gap-1"><div className="w-2 h-2 bg-cyan"></div> Domain</span>
                  <span className="flex items-center gap-1"><div className="w-2 h-2 bg-muted-foreground"></div> TLD</span>
                  <span className="flex items-center gap-1"><div className="w-2 h-2 bg-neon-yellow"></div> Path</span>
                  <span className="flex items-center gap-1"><div className="w-2 h-2 bg-orange-500"></div> Query</span>
                </div>
              </div>
            </div>

            {/* Indicators */}
            {results.indicators && results.indicators.length > 0 && (
              <div className="bg-surface border border-border p-6" data-testid="indicators">
                <div className="flex items-center gap-2 mb-4">
                  <AlertTriangle className="w-4 h-4 text-neon-yellow" />
                  <span className="font-heading text-sm font-bold text-white">THREAT INDICATORS ({results.indicators.length})</span>
                </div>
                
                <div className="space-y-2">
                  {results.indicators.map((indicator, idx) => (
                    <div 
                      key={idx}
                      className={`p-3 border-l-2 ${
                        indicator.severity === 'critical' ? 'border-l-neon-red bg-neon-red/5' :
                        indicator.severity === 'high' ? 'border-l-orange-500 bg-orange-500/5' :
                        indicator.severity === 'medium' ? 'border-l-neon-yellow bg-neon-yellow/5' :
                        'border-l-cyan bg-cyan/5'
                      }`}
                    >
                      <div className="flex items-start gap-3">
                        {getIndicatorIcon(indicator.type)}
                        <div className="flex-1">
                          <p className="text-sm text-white">{indicator.message}</p>
                          <Badge variant="outline" className={`mt-1 text-[10px] ${
                            indicator.severity === 'critical' ? 'border-neon-red text-neon-red' :
                            indicator.severity === 'high' ? 'border-orange-500 text-orange-500' :
                            indicator.severity === 'medium' ? 'border-neon-yellow text-neon-yellow' :
                            'border-cyan text-cyan'
                          }`}>
                            {indicator.severity.toUpperCase()}
                          </Badge>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Redirect Chain */}
            {results.redirect_analysis?.chain && results.redirect_analysis.chain.length > 0 && (
              <Collapsible open={expandedSections.redirects} onOpenChange={() => toggleSection('redirects')}>
                <div className="bg-surface border border-border">
                  <CollapsibleTrigger className="w-full p-4 flex items-center justify-between hover:bg-surface-hover transition-colors">
                    <div className="flex items-center gap-2">
                      <GitBranch className="w-4 h-4 text-purple" />
                      <span className="font-heading text-sm font-bold text-white">REDIRECT CHAIN</span>
                      <Badge variant="outline" className="text-[10px]">{results.redirect_analysis.total_redirects} redirects</Badge>
                    </div>
                    {expandedSections.redirects ? <ChevronDown className="w-4 h-4 text-muted-foreground" /> : <ChevronRight className="w-4 h-4 text-muted-foreground" />}
                  </CollapsibleTrigger>
                  <CollapsibleContent>
                    <div className="p-4 pt-0 space-y-2">
                      {results.redirect_analysis.chain.map((hop, idx) => (
                        <div key={idx} className="flex items-center gap-3">
                          <div className={`w-8 h-8 flex items-center justify-center border ${
                            hop.type === 'initial' ? 'border-cyan bg-cyan/10' :
                            hop.type === 'final' ? 'border-neon-green bg-neon-green/10' :
                            'border-purple bg-purple/10'
                          }`}>
                            <span className="text-xs font-mono">{idx + 1}</span>
                          </div>
                          {idx < results.redirect_analysis.chain.length - 1 && (
                            <ArrowRight className="w-4 h-4 text-muted-foreground" />
                          )}
                          <div className="flex-1 min-w-0">
                            <p className="text-xs text-white font-mono truncate">{hop.url}</p>
                            <div className="flex items-center gap-2 mt-1">
                              <Badge variant="outline" className="text-[10px]">{hop.status}</Badge>
                              <Badge variant="outline" className="text-[10px]">{hop.type}</Badge>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </CollapsibleContent>
                </div>
              </Collapsible>
            )}

            {/* Detailed Analysis Sections */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {/* Domain Analysis */}
              <Collapsible open={expandedSections.domain} onOpenChange={() => toggleSection('domain')}>
                <div className="bg-surface border border-border">
                  <CollapsibleTrigger className="w-full p-4 flex items-center justify-between hover:bg-surface-hover transition-colors">
                    <div className="flex items-center gap-2">
                      <Globe className="w-4 h-4 text-cyan" />
                      <span className="font-heading text-sm font-bold text-white">DOMAIN ANALYSIS</span>
                    </div>
                    {expandedSections.domain ? <ChevronDown className="w-4 h-4 text-muted-foreground" /> : <ChevronRight className="w-4 h-4 text-muted-foreground" />}
                  </CollapsibleTrigger>
                  <CollapsibleContent>
                    <div className="p-4 pt-0 space-y-2 font-mono text-sm">
                      {Object.entries(results.domain_analysis || {}).map(([key, value]) => (
                        <div key={key} className="flex justify-between">
                          <span className="text-muted-foreground">{key}</span>
                          <span className="text-cyan">{String(value) || "(none)"}</span>
                        </div>
                      ))}
                    </div>
                  </CollapsibleContent>
                </div>
              </Collapsible>

              {/* Query Parameters */}
              <Collapsible open={expandedSections.query} onOpenChange={() => toggleSection('query')}>
                <div className="bg-surface border border-border">
                  <CollapsibleTrigger className="w-full p-4 flex items-center justify-between hover:bg-surface-hover transition-colors">
                    <div className="flex items-center gap-2">
                      <Search className="w-4 h-4 text-neon-yellow" />
                      <span className="font-heading text-sm font-bold text-white">QUERY ANALYSIS</span>
                    </div>
                    {expandedSections.query ? <ChevronDown className="w-4 h-4 text-muted-foreground" /> : <ChevronRight className="w-4 h-4 text-muted-foreground" />}
                  </CollapsibleTrigger>
                  <CollapsibleContent>
                    <div className="p-4 pt-0 space-y-2 font-mono text-sm">
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">Total Parameters</span>
                        <span className="text-cyan">{results.query_analysis?.total_params || 0}</span>
                      </div>
                      {results.query_analysis?.sensitive_params?.length > 0 && (
                        <div className="p-2 bg-neon-red/10 border border-neon-red/30">
                          <span className="text-neon-red text-xs">Sensitive: {results.query_analysis.sensitive_params.join(', ')}</span>
                        </div>
                      )}
                    </div>
                  </CollapsibleContent>
                </div>
              </Collapsible>
            </div>

            {/* No threats found */}
            {results.indicators?.length === 0 && results.trust_score >= 80 && (
              <div className="bg-neon-green/10 border border-neon-green/30 p-6 text-center">
                <ShieldCheck className="w-12 h-12 text-neon-green mx-auto mb-4" />
                <h3 className="font-heading text-lg font-bold text-neon-green mb-2">URL APPEARS SAFE</h3>
                <p className="text-sm text-muted-foreground">No significant threats detected. Always exercise caution with unfamiliar links.</p>
              </div>
            )}
          </div>
        )}

        {/* Empty State */}
        {!results && !scanning && (
          <div className="bg-surface border border-border p-12 text-center">
            <Scan className="w-16 h-16 text-muted-foreground mx-auto mb-4" />
            <h3 className="font-heading text-lg font-bold text-white mb-2">Deep Link Forensic Scanner</h3>
            <p className="text-sm text-muted-foreground max-w-md mx-auto">
              Enter a URL above to perform comprehensive threat analysis including domain structure, 
              redirect chain detection, trust scoring, and suspicious pattern identification.
            </p>
            
            <div className="mt-8 grid grid-cols-2 md:grid-cols-4 gap-4 max-w-2xl mx-auto">
              {[
                { icon: Globe, label: "Domain Analysis" },
                { icon: Lock, label: "Protocol Check" },
                { icon: GitBranch, label: "Redirect Chain" },
                { icon: Shield, label: "Trust Score" }
              ].map((feature, idx) => (
                <div key={idx} className="p-4 bg-void border border-border">
                  <feature.icon className="w-6 h-6 text-cyan mx-auto mb-2" />
                  <span className="text-xs text-muted-foreground font-mono">{feature.label}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
