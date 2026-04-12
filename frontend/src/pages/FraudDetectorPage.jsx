import { useState } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { updateToolStats } from "../utils/statsTracker";
import { 
  ArrowLeft, UserX, AlertTriangle, Shield, ShieldAlert, 
  Play, Loader2, CheckCircle, XCircle, Mail
} from "lucide-react";
import { Button } from "../components/ui/button";
import { Textarea } from "../components/ui/textarea";
import { ScrollArea } from "../components/ui/scroll-area";
import { Badge } from "../components/ui/badge";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function FraudDetectorPage() {
  const navigate = useNavigate();
  const [content, setContent] = useState("");
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState(null);

  const analyzeContent = async () => {
    if (!content.trim()) {
      toast.error("Please enter content to analyze");
      return;
    }

    setLoading(true);
    try {
      const response = await axios.post(`${API}/tools/fraud-detector`, {
        target: content.trim(),
        options: {}
      }, { withCredentials: true });
      
      setResults(response.data.results);
      updateToolStats("fraud-detector");
      toast.success("Analysis complete!");
    } catch (error) {
      toast.error("Analysis failed");
    } finally {
      setLoading(false);
    }
  };

  const getProbabilityColor = (prob) => ({
    "VERY HIGH": "text-neon-red border-neon-red bg-neon-red/10",
    "HIGH": "text-orange-500 border-orange-500 bg-orange-500/10",
    "MEDIUM": "text-neon-yellow border-neon-yellow bg-neon-yellow/10",
    "LOW": "text-cyan border-cyan bg-cyan/10",
    "MINIMAL": "text-neon-green border-neon-green bg-neon-green/10"
  })[prob] || "text-muted border-muted";

  return (
    <div className="min-h-screen bg-void grid-pattern" data-testid="fraud-detector-page">
      <div className="border-b border-border bg-void/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="icon" onClick={() => navigate('/')} className="text-muted-foreground hover:text-cyan">
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <div>
              <h1 className="font-heading text-xl font-bold text-white flex items-center gap-2">
                <UserX className="w-5 h-5 text-neon-red" />
                Identity Fraud Detector
              </h1>
              <p className="text-xs text-muted-foreground font-mono">Detect scams & impersonation</p>
            </div>
          </div>
          <Badge variant="outline" className="border-neon-red text-neon-red">FRAUD DETECTION</Badge>
        </div>
      </div>

      <div className="max-w-6xl mx-auto px-4 py-6">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Input Panel */}
          <div className="bg-surface border border-border p-6">
            <div className="flex items-center gap-2 mb-4">
              <Mail className="w-4 h-4 text-cyan" />
              <span className="font-heading text-sm font-bold text-white">CONTENT TO ANALYZE</span>
            </div>
            
            <Textarea
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="Paste suspicious email, message, or content to analyze for fraud indicators..."
              className="bg-void border-border text-white font-mono text-sm h-64 mb-4"
            />

            <Button onClick={analyzeContent} disabled={loading} className="w-full btn-cyber">
              {loading ? (
                <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> ANALYZING...</>
              ) : (
                <><Play className="w-4 h-4 mr-2" /> ANALYZE FOR FRAUD</>
              )}
            </Button>

            {/* Example templates */}
            <div className="mt-4 pt-4 border-t border-border">
              <p className="text-xs text-muted-foreground mb-2">Try these examples:</p>
              <div className="space-y-2">
                <button
                  onClick={() => setContent("URGENT: Your account has been suspended! Click here immediately to verify your identity and restore access. Wire $500 gift card to avoid permanent closure.")}
                  className="w-full text-left p-2 bg-void border border-border text-xs text-muted-foreground hover:border-cyan/50 transition-colors"
                >
                  Suspicious urgency + payment request
                </button>
                <button
                  onClick={() => setContent("Hi, this is your bank. Please provide your password, SSN, and credit card number to verify your account.")}
                  className="w-full text-left p-2 bg-void border border-border text-xs text-muted-foreground hover:border-cyan/50 transition-colors"
                >
                  Info request phishing
                </button>
              </div>
            </div>
          </div>

          {/* Results Panel */}
          <div className="bg-surface border border-border">
            <div className="p-4 border-b border-border">
              <div className="flex items-center gap-2">
                <Shield className="w-4 h-4 text-neon-green" />
                <span className="font-heading text-sm font-bold text-white">ANALYSIS RESULTS</span>
              </div>
            </div>

            <ScrollArea className="h-[500px] p-4">
              {results ? (
                <div className="space-y-6">
                  {/* Fraud Score */}
                  <div className="text-center p-6 bg-void border border-border">
                    {results.fraud_probability === "MINIMAL" || results.fraud_probability === "LOW" ? (
                      <Shield className="w-16 h-16 mx-auto text-neon-green mb-4" />
                    ) : (
                      <ShieldAlert className="w-16 h-16 mx-auto text-neon-red mb-4 animate-pulse" />
                    )}
                    
                    <div className="font-heading text-4xl font-black text-white mb-2">
                      {results.fraud_score}%
                    </div>
                    <p className="text-xs text-muted-foreground mb-4">FRAUD SCORE</p>
                    
                    <Badge className={`text-lg px-6 py-2 ${getProbabilityColor(results.fraud_probability)}`}>
                      {results.fraud_probability}
                    </Badge>
                    
                    <p className="mt-4 text-sm text-muted-foreground">{results.scam_type}</p>
                  </div>

                  {/* Indicators */}
                  {results.indicators && results.indicators.length > 0 && (
                    <div>
                      <h3 className="font-heading text-sm font-bold text-white mb-3">
                        FRAUD INDICATORS ({results.indicator_count})
                      </h3>
                      <div className="space-y-3">
                        {results.indicators.map((indicator, idx) => (
                          <div key={idx} className={`p-3 border-l-2 ${
                            indicator.severity === 'CRITICAL' ? 'border-l-neon-red bg-neon-red/5' :
                            indicator.severity === 'HIGH' ? 'border-l-orange-500 bg-orange-500/5' :
                            indicator.severity === 'MEDIUM' ? 'border-l-neon-yellow bg-neon-yellow/5' :
                            'border-l-cyan bg-cyan/5'
                          }`}>
                            <div className="flex items-start gap-2">
                              <XCircle className={`w-4 h-4 mt-0.5 ${
                                indicator.severity === 'CRITICAL' ? 'text-neon-red' :
                                indicator.severity === 'HIGH' ? 'text-orange-500' :
                                'text-neon-yellow'
                              }`} />
                              <div>
                                <p className="text-sm text-white font-bold">{indicator.type}</p>
                                <p className="text-xs text-muted-foreground mt-1">{indicator.description}</p>
                                {indicator.found && (
                                  <p className="text-xs text-cyan mt-1">Found: {indicator.found.join(', ')}</p>
                                )}
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Advice */}
                  {results.advice && (
                    <div className="p-4 bg-neon-green/5 border border-neon-green/30">
                      <div className="flex items-center gap-2 mb-3">
                        <CheckCircle className="w-4 h-4 text-neon-green" />
                        <span className="text-xs text-neon-green font-bold">SAFETY ADVICE</span>
                      </div>
                      <ul className="space-y-2">
                        {results.advice.map((tip, idx) => (
                          <li key={idx} className="text-xs text-muted-foreground flex items-start gap-2">
                            <span className="text-neon-green">•</span>
                            {tip}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              ) : (
                <div className="h-full flex items-center justify-center text-center">
                  <div>
                    <UserX className="w-12 h-12 text-muted-foreground mx-auto mb-4" />
                    <p className="text-sm text-muted-foreground">Paste content to analyze for fraud indicators</p>
                  </div>
                </div>
              )}
            </ScrollArea>
          </div>
        </div>
      </div>
    </div>
  );
}
