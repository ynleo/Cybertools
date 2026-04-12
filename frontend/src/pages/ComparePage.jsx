import { useState } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { ArrowLeft, GitCompare, Play, Loader2, Plus, X, FileText } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { ScrollArea } from "../components/ui/scroll-area";
import { Badge } from "../components/ui/badge";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const COMPARE_TOOLS = [
  { id: "ip-lookup", label: "IP Lookup" },
  { id: "dns-lookup", label: "DNS Lookup" },
  { id: "whois-lookup", label: "WHOIS Lookup" },
  { id: "http-headers", label: "HTTP Headers" },
  { id: "tech-detect", label: "Tech Detection" },
  { id: "ssl-info", label: "SSL/TLS Info" },
  { id: "email-lookup", label: "Email Lookup" },
  { id: "hash-lookup", label: "Hash Identifier" },
  { id: "port-scan", label: "Port Scanner" },
  { id: "robots-sitemap", label: "Robots & Sitemap" },
];

export default function ComparePage() {
  const navigate = useNavigate();
  const [toolId, setToolId] = useState("ip-lookup");
  const [targets, setTargets] = useState(["", ""]);
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);

  const addTarget = () => {
    if (targets.length < 5) setTargets([...targets, ""]);
  };

  const removeTarget = (idx) => {
    if (targets.length > 2) setTargets(targets.filter((_, i) => i !== idx));
  };

  const updateTarget = (idx, val) => {
    const updated = [...targets];
    updated[idx] = val;
    setTargets(updated);
  };

  const runComparison = async () => {
    const validTargets = targets.filter(t => t.trim());
    if (validTargets.length < 2) {
      toast.error("Enter at least 2 targets");
      return;
    }
    setLoading(true);
    try {
      const { data } = await axios.post(`${API}/tools/compare`, { tool_id: toolId, targets: validTargets });
      setResults(data);
      toast.success(`Compared ${data.comparison_count} targets`);
    } catch (e) {
      toast.error(e.response?.data?.detail || "Comparison failed");
    }
    setLoading(false);
  };

  const downloadPDF = async (target, resultData) => {
    try {
      toast.info("Generating PDF...");
      const response = await axios.post(`${API}/report/pdf`, {
        tool_name: toolId, target, results: resultData, timestamp: results?.timestamp
      }, { responseType: 'blob' });
      const url = URL.createObjectURL(new Blob([response.data], { type: 'application/pdf' }));
      const a = document.createElement('a');
      a.href = url;
      a.download = `argus_compare_${toolId}_${target}_${Date.now()}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
      toast.success("PDF downloaded!");
    } catch (e) {
      toast.error("PDF generation failed");
    }
  };

  const renderValue = (val) => {
    if (val === null || val === undefined) return <span className="text-muted-foreground">N/A</span>;
    if (typeof val === 'boolean') return <span className={val ? "text-neon-green font-bold" : "text-neon-red font-bold"}>{String(val).toUpperCase()}</span>;
    if (typeof val === 'number') return <span className="text-purple font-mono">{val}</span>;
    if (typeof val === 'string' && val.startsWith('http')) return <a href={val} target="_blank" rel="noopener noreferrer" className="text-cyan hover:text-white text-[10px] break-all">{val.slice(0, 40)}...</a>;
    if (Array.isArray(val)) return <span className="text-muted-foreground">[{val.length} items]</span>;
    if (typeof val === 'object') return <span className="text-muted-foreground">{JSON.stringify(val).slice(0, 60)}...</span>;
    return <span className="text-white/90 break-all">{String(val).slice(0, 80)}</span>;
  };

  // Get all unique keys across all results for comparison table
  const getComparisonKeys = () => {
    if (!results?.results) return [];
    const keys = new Set();
    results.results.forEach(r => {
      if (r.status === "success" && r.data) {
        Object.keys(r.data).forEach(k => keys.add(k));
      }
    });
    return Array.from(keys);
  };

  return (
    <div className="min-h-screen bg-void grid-pattern" data-testid="compare-page">
      <div className="border-b border-border bg-void/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="icon" onClick={() => navigate('/')} className="text-muted-foreground hover:text-cyan" data-testid="back-btn">
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <div>
              <h1 className="font-heading text-lg font-bold text-white flex items-center gap-2">
                <GitCompare className="w-5 h-5 text-cyan" />
                Result Comparison Mode
              </h1>
              <p className="text-[10px] text-muted-foreground font-mono">SIDE-BY-SIDE OSINT ANALYSIS</p>
            </div>
          </div>
          <Badge variant="outline" className="border-cyan text-cyan">COMPARISON</Badge>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 py-6">
        {/* Input Panel */}
        <div className="p-4 border border-border bg-surface mb-6" data-testid="compare-input">
          <div className="flex items-center gap-4 mb-4 flex-wrap">
            <span className="text-xs font-mono text-muted-foreground">TOOL:</span>
            <select
              value={toolId}
              onChange={(e) => setToolId(e.target.value)}
              className="bg-void border border-border text-white text-sm font-mono px-3 py-1.5 focus:border-cyan outline-none"
              data-testid="tool-selector"
            >
              {COMPARE_TOOLS.map(t => <option key={t.id} value={t.id}>{t.label}</option>)}
            </select>
          </div>

          <div className="space-y-2 mb-4">
            {targets.map((t, idx) => (
              <div key={idx} className="flex items-center gap-2">
                <span className="text-[10px] font-mono text-cyan w-6">#{idx + 1}</span>
                <Input
                  value={t}
                  onChange={(e) => updateTarget(idx, e.target.value)}
                  placeholder={`Target ${idx + 1}...`}
                  className="bg-void border-border text-white font-mono text-sm flex-1"
                  data-testid={`target-${idx}`}
                />
                {targets.length > 2 && (
                  <Button variant="ghost" size="icon" onClick={() => removeTarget(idx)} className="text-muted-foreground hover:text-neon-red h-8 w-8">
                    <X className="w-3.5 h-3.5" />
                  </Button>
                )}
              </div>
            ))}
          </div>

          <div className="flex gap-2">
            {targets.length < 5 && (
              <Button variant="outline" size="sm" onClick={addTarget} className="border-border text-muted-foreground hover:text-cyan text-xs" data-testid="add-target">
                <Plus className="w-3 h-3 mr-1" /> Add Target
              </Button>
            )}
            <Button onClick={runComparison} disabled={loading} className="btn-cyber flex-1" data-testid="run-compare">
              {loading ? <><Loader2 className="w-4 h-4 mr-2 animate-spin" />COMPARING...</> : <><GitCompare className="w-4 h-4 mr-2" />COMPARE</>}
            </Button>
          </div>
        </div>

        {/* Results Comparison Table */}
        {results && (
          <div className="border border-border bg-surface" data-testid="compare-results">
            <div className="p-3 border-b border-border flex items-center justify-between">
              <span className="font-heading text-xs font-bold text-white">COMPARISON: {results.tool_id.toUpperCase()}</span>
              <span className="text-[10px] text-muted-foreground font-mono">{results.comparison_count} targets</span>
            </div>

            <ScrollArea className="max-h-[600px]">
              <div className="overflow-x-auto">
                <table className="w-full text-xs font-mono">
                  <thead>
                    <tr className="border-b border-border">
                      <th className="p-3 text-left text-cyan text-[10px] uppercase sticky left-0 bg-surface min-w-[120px]">Field</th>
                      {results.results.map((r, i) => (
                        <th key={i} className="p-3 text-left min-w-[200px]">
                          <div className="flex items-center justify-between">
                            <span className={`text-[10px] uppercase ${r.status === 'success' ? 'text-neon-green' : 'text-neon-red'}`}>
                              {r.target}
                            </span>
                            {r.status === 'success' && (
                              <Button variant="ghost" size="icon" onClick={() => downloadPDF(r.target, r.data)} className="h-6 w-6 text-muted-foreground hover:text-neon-green" title="Download PDF">
                                <FileText className="w-3 h-3" />
                              </Button>
                            )}
                          </div>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {getComparisonKeys().map(key => (
                      <tr key={key} className="border-b border-border/50 hover:bg-cyan/5">
                        <td className="p-3 text-cyan text-[10px] uppercase sticky left-0 bg-surface">{key.replace(/_/g, ' ')}</td>
                        {results.results.map((r, i) => {
                          const val = r.status === 'success' ? r.data?.[key] : null;
                          // Highlight differences
                          const allVals = results.results.map(rr => rr.status === 'success' ? JSON.stringify(rr.data?.[key]) : null);
                          const isDifferent = new Set(allVals.filter(Boolean)).size > 1;
                          return (
                            <td key={i} className={`p-3 ${isDifferent ? 'bg-neon-yellow/5' : ''}`}>
                              {r.status === 'error' ? <span className="text-neon-red">{r.error}</span> : renderValue(val)}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </ScrollArea>
          </div>
        )}
      </div>
    </div>
  );
}
