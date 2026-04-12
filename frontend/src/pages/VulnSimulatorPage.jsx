import { useState } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { updateToolStats } from "../utils/statsTracker";
import { 
  ArrowLeft, Play, Bug, ShieldAlert, ShieldCheck, AlertTriangle, 
  CheckCircle, XCircle, Loader2, Shield
} from "lucide-react";
import { Button } from "../components/ui/button";
import { Textarea } from "../components/ui/textarea";
import { ScrollArea } from "../components/ui/scroll-area";
import { Badge } from "../components/ui/badge";
import { Progress } from "../components/ui/progress";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function VulnSimulatorPage() {
  const navigate = useNavigate();
  const [input, setInput] = useState("");
  const [scanning, setScanning] = useState(false);
  const [currentStep, setCurrentStep] = useState(-1);
  const [results, setResults] = useState(null);
  const [scanProgress, setScanProgress] = useState(0);

  const scanSteps = [
    "Weak Password Analysis",
    "SQL Injection Detection",
    "XSS Pattern Detection",
    "Command Injection Detection",
    "Path Traversal Detection",
    "LDAP Injection Detection"
  ];

  const runSimulation = async () => {
    if (!input.trim()) {
      toast.error("Please enter input to test");
      return;
    }

    setScanning(true);
    setResults(null);
    setCurrentStep(0);
    setScanProgress(0);

    // Animate through steps
    for (let i = 0; i < scanSteps.length; i++) {
      setCurrentStep(i);
      setScanProgress(((i + 1) / scanSteps.length) * 100);
      await new Promise(resolve => setTimeout(resolve, 400));
    }

    try {
      const response = await axios.post(`${API}/tools/vuln-simulator`, {
        target: input.trim(),
        options: {}
      }, { withCredentials: true });
      
      setResults(response.data.results);
      updateToolStats("vuln-simulator");
      toast.success("Vulnerability scan completed!");
    } catch (error) {
      toast.error("Scan failed");
    } finally {
      setScanning(false);
      setCurrentStep(-1);
    }
  };

  const getRiskColor = (risk) => {
    const colors = {
      CRITICAL: "text-neon-red bg-neon-red/10 border-neon-red",
      HIGH: "text-orange-500 bg-orange-500/10 border-orange-500",
      MEDIUM: "text-neon-yellow bg-neon-yellow/10 border-neon-yellow",
      LOW: "text-cyan bg-cyan/10 border-cyan",
      SAFE: "text-neon-green bg-neon-green/10 border-neon-green"
    };
    return colors[risk] || colors.MEDIUM;
  };

  return (
    <div className="min-h-screen bg-void grid-pattern" data-testid="vuln-simulator-page">
      <div className="border-b border-border bg-void/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="icon" onClick={() => navigate('/')} className="text-muted-foreground hover:text-cyan">
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <div>
              <h1 className="font-heading text-xl font-bold text-white flex items-center gap-2">
                <Bug className="w-5 h-5 text-neon-red" />
                Vulnerability Simulator
              </h1>
              <p className="text-xs text-muted-foreground font-mono">Safe vulnerability testing scenarios</p>
            </div>
          </div>
          <Badge variant="outline" className="border-neon-red text-neon-red">SIMULATOR</Badge>
        </div>
      </div>

      <div className="max-w-6xl mx-auto px-4 py-6">
        {/* Input Section */}
        <div className="bg-surface border border-border p-6 mb-6">
          <div className="flex items-center gap-2 mb-4">
            <Bug className="w-4 h-4 text-cyan" />
            <span className="font-heading text-sm font-bold text-white">TEST INPUT</span>
          </div>
          
          <Textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Enter input to test for vulnerabilities (e.g., password, SQL query, user input)..."
            className="bg-void border-border text-white font-mono text-sm h-32 mb-4"
            disabled={scanning}
          />

          <Button onClick={runSimulation} disabled={scanning} className="btn-cyber">
            {scanning ? (
              <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> SCANNING...</>
            ) : (
              <><Play className="w-4 h-4 mr-2" /> RUN SIMULATION</>
            )}
          </Button>

          {/* Scan Progress */}
          {scanning && (
            <div className="mt-6">
              <Progress value={scanProgress} className="h-2 bg-void mb-4" />
              <div className="grid grid-cols-2 md:grid-cols-3 gap-2">
                {scanSteps.map((step, idx) => (
                  <div key={idx} className={`p-2 border transition-all ${
                    idx === currentStep ? 'border-neon-red bg-neon-red/10 animate-pulse' :
                    idx < currentStep ? 'border-neon-green/50 bg-neon-green/5' :
                    'border-border bg-void/50'
                  }`}>
                    <div className="flex items-center gap-2">
                      {idx < currentStep ? <CheckCircle className="w-3 h-3 text-neon-green" /> :
                       idx === currentStep ? <Loader2 className="w-3 h-3 text-neon-red animate-spin" /> :
                       <Shield className="w-3 h-3 text-muted-foreground" />}
                      <span className="text-[10px] font-mono truncate">{step}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Results */}
        {results && (
          <div className="space-y-6">
            {/* Summary */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="bg-surface border border-border p-6 text-center">
                {results.is_safe ? (
                  <ShieldCheck className="w-16 h-16 mx-auto text-neon-green mb-4" />
                ) : (
                  <ShieldAlert className="w-16 h-16 mx-auto text-neon-red mb-4 animate-pulse" />
                )}
                <Badge className={`text-lg px-6 py-2 ${getRiskColor(results.overall_risk)}`}>
                  {results.overall_risk}
                </Badge>
                <p className="text-xs text-muted-foreground mt-2">OVERALL RISK</p>
              </div>

              <div className="bg-surface border border-border p-6 text-center">
                <div className="font-heading text-5xl font-black text-white mb-2">
                  {results.vulnerability_count}
                </div>
                <p className="text-xs text-muted-foreground">VULNERABILITIES FOUND</p>
              </div>

              <div className="bg-surface border border-border p-6 text-center">
                <div className="font-heading text-5xl font-black text-cyan mb-2">
                  {results.risk_score}
                </div>
                <p className="text-xs text-muted-foreground">RISK SCORE</p>
              </div>
            </div>

            {/* Vulnerabilities */}
            {results.vulnerabilities && results.vulnerabilities.length > 0 && (
              <div className="bg-surface border border-border p-6">
                <div className="flex items-center gap-2 mb-4">
                  <AlertTriangle className="w-4 h-4 text-neon-yellow" />
                  <span className="font-heading text-sm font-bold text-white">
                    VULNERABILITIES DETECTED ({results.vulnerability_count})
                  </span>
                </div>
                
                <div className="space-y-4">
                  {results.vulnerabilities.map((vuln, idx) => (
                    <div key={idx} className={`p-4 border-l-4 ${
                      vuln.severity === 'CRITICAL' ? 'border-l-neon-red bg-neon-red/5' :
                      vuln.severity === 'HIGH' ? 'border-l-orange-500 bg-orange-500/5' :
                      vuln.severity === 'MEDIUM' ? 'border-l-neon-yellow bg-neon-yellow/5' :
                      'border-l-cyan bg-cyan/5'
                    }`}>
                      <div className="flex items-start justify-between mb-2">
                        <h4 className="font-heading text-white font-bold">{vuln.type}</h4>
                        <Badge variant="outline" className={getRiskColor(vuln.severity)}>
                          {vuln.severity}
                        </Badge>
                      </div>
                      <p className="text-sm text-muted-foreground mb-3">{vuln.details}</p>
                      <div className="p-3 bg-neon-green/5 border border-neon-green/30">
                        <div className="flex items-center gap-2 mb-1">
                          <CheckCircle className="w-3 h-3 text-neon-green" />
                          <span className="text-xs text-neon-green font-bold">FIX</span>
                        </div>
                        <p className="text-xs text-muted-foreground">{vuln.fix}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Safe Result */}
            {results.is_safe && (
              <div className="bg-neon-green/10 border border-neon-green/30 p-6 text-center">
                <ShieldCheck className="w-12 h-12 text-neon-green mx-auto mb-4" />
                <h3 className="font-heading text-lg font-bold text-neon-green mb-2">INPUT APPEARS SAFE</h3>
                <p className="text-sm text-muted-foreground">No obvious vulnerabilities detected in this input.</p>
              </div>
            )}
          </div>
        )}

        {/* Empty State */}
        {!results && !scanning && (
          <div className="bg-surface border border-border p-12 text-center">
            <Bug className="w-16 h-16 text-muted-foreground mx-auto mb-4" />
            <h3 className="font-heading text-lg font-bold text-white mb-2">Vulnerability Simulator</h3>
            <p className="text-sm text-muted-foreground max-w-md mx-auto">
              Test inputs for common vulnerabilities including SQL injection, XSS, command injection, and weak passwords.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
