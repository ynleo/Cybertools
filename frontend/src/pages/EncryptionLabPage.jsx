import { useState } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { updateToolStats } from "../utils/statsTracker";
import { 
  ArrowLeft, Lock, Unlock, Key, Copy, Play, 
  Shield, AlertTriangle, Info, Loader2
} from "lucide-react";
import { Button } from "../components/ui/button";
import { Textarea } from "../components/ui/textarea";
import { ScrollArea } from "../components/ui/scroll-area";
import { Badge } from "../components/ui/badge";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const algorithms = [
  { id: 'base64', name: 'Base64', type: 'Encoding', reversible: true },
  { id: 'hex', name: 'Hexadecimal', type: 'Encoding', reversible: true },
  { id: 'rot13', name: 'ROT13', type: 'Cipher', reversible: true },
  { id: 'md5', name: 'MD5', type: 'Hash', reversible: false },
  { id: 'sha256', name: 'SHA-256', type: 'Hash', reversible: false },
  { id: 'sha512', name: 'SHA-512', type: 'Hash', reversible: false },
  { id: 'aes_sim', name: 'AES-256 (Sim)', type: 'Encryption', reversible: false },
  { id: 'rsa_sim', name: 'RSA-2048 (Sim)', type: 'Encryption', reversible: false },
];

export default function EncryptionLabPage() {
  const navigate = useNavigate();
  const [input, setInput] = useState("");
  const [selectedAlgo, setSelectedAlgo] = useState("base64");
  const [mode, setMode] = useState("encode");
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState(null);

  const runEncryption = async () => {
    if (!input.trim()) {
      toast.error("Please enter text to process");
      return;
    }

    setLoading(true);
    try {
      const response = await axios.post(`${API}/tools/encryption-lab`, {
        target: input.trim(),
        options: { algorithm: selectedAlgo, mode }
      }, { withCredentials: true });
      
      setResults(response.data.results);
      updateToolStats("encryption-lab");
      toast.success("Processing complete!");
    } catch (error) {
      toast.error("Processing failed");
    } finally {
      setLoading(false);
    }
  };

  const copyOutput = () => {
    if (results?.output) {
      navigator.clipboard.writeText(results.output);
      toast.success("Copied to clipboard!");
    }
  };

  const getStrengthColor = (level) => ({
    "MILITARY GRADE": "text-neon-green border-neon-green",
    "VERY STRONG": "text-neon-green border-neon-green",
    "STRONG": "text-cyan border-cyan",
    "WEAK": "text-neon-yellow border-neon-yellow",
    "NONE": "text-neon-red border-neon-red"
  })[level] || "text-muted border-muted";

  return (
    <div className="min-h-screen bg-void grid-pattern" data-testid="encryption-lab-page">
      <div className="border-b border-border bg-void/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="icon" onClick={() => navigate('/')} className="text-muted-foreground hover:text-cyan">
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <div>
              <h1 className="font-heading text-xl font-bold text-white flex items-center gap-2">
                <Key className="w-5 h-5 text-neon-green" />
                Encryption Lab
              </h1>
              <p className="text-xs text-muted-foreground font-mono">Cryptography simulator & encoder</p>
            </div>
          </div>
          <Badge variant="outline" className="border-neon-green text-neon-green">CRYPTO LAB</Badge>
        </div>
      </div>

      <div className="max-w-6xl mx-auto px-4 py-6">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Input Panel */}
          <div className="space-y-4">
            <div className="bg-surface border border-border p-6">
              <div className="flex items-center gap-2 mb-4">
                <Lock className="w-4 h-4 text-cyan" />
                <span className="font-heading text-sm font-bold text-white">INPUT</span>
              </div>
              
              <Textarea
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Enter text to encrypt, hash, or encode..."
                className="bg-void border-border text-white font-mono text-sm h-32 mb-4"
              />

              {/* Algorithm Selection */}
              <div className="mb-4">
                <label className="text-xs text-muted-foreground font-mono mb-2 block">ALGORITHM</label>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  {algorithms.map(algo => (
                    <button
                      key={algo.id}
                      onClick={() => setSelectedAlgo(algo.id)}
                      className={`p-2 border text-xs font-mono transition-all ${
                        selectedAlgo === algo.id 
                          ? 'border-cyan bg-cyan/10 text-cyan' 
                          : 'border-border text-muted-foreground hover:border-cyan/50'
                      }`}
                    >
                      {algo.name}
                    </button>
                  ))}
                </div>
              </div>

              {/* Mode Selection */}
              {algorithms.find(a => a.id === selectedAlgo)?.reversible && (
                <div className="mb-4">
                  <label className="text-xs text-muted-foreground font-mono mb-2 block">MODE</label>
                  <div className="flex gap-2">
                    <button
                      onClick={() => setMode('encode')}
                      className={`flex-1 p-2 border text-xs font-mono flex items-center justify-center gap-2 ${
                        mode === 'encode' ? 'border-neon-green bg-neon-green/10 text-neon-green' : 'border-border text-muted-foreground'
                      }`}
                    >
                      <Lock className="w-3 h-3" /> Encode
                    </button>
                    <button
                      onClick={() => setMode('decode')}
                      className={`flex-1 p-2 border text-xs font-mono flex items-center justify-center gap-2 ${
                        mode === 'decode' ? 'border-purple bg-purple/10 text-purple' : 'border-border text-muted-foreground'
                      }`}
                    >
                      <Unlock className="w-3 h-3" /> Decode
                    </button>
                  </div>
                </div>
              )}

              <Button onClick={runEncryption} disabled={loading} className="w-full btn-cyber">
                {loading ? (
                  <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> PROCESSING...</>
                ) : (
                  <><Play className="w-4 h-4 mr-2" /> EXECUTE</>
                )}
              </Button>
            </div>

            {/* Algorithm Info */}
            <div className="bg-surface border border-border p-4">
              <div className="flex items-center gap-2 mb-2">
                <Info className="w-4 h-4 text-purple" />
                <span className="text-xs text-purple font-bold">ALGORITHM INFO</span>
              </div>
              {algorithms.find(a => a.id === selectedAlgo) && (
                <div className="text-xs text-muted-foreground space-y-1">
                  <p>Type: {algorithms.find(a => a.id === selectedAlgo)?.type}</p>
                  <p>Reversible: {algorithms.find(a => a.id === selectedAlgo)?.reversible ? 'Yes' : 'No (One-way)'}</p>
                </div>
              )}
            </div>
          </div>

          {/* Output Panel */}
          <div className="bg-surface border border-border">
            <div className="p-4 border-b border-border flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Unlock className="w-4 h-4 text-neon-green" />
                <span className="font-heading text-sm font-bold text-white">OUTPUT</span>
              </div>
              {results && (
                <Button variant="ghost" size="sm" onClick={copyOutput} className="text-cyan">
                  <Copy className="w-4 h-4 mr-2" /> Copy
                </Button>
              )}
            </div>

            <ScrollArea className="h-[400px] p-4">
              {results ? (
                <div className="space-y-4">
                  {/* Result */}
                  <div className="p-4 bg-void border border-border">
                    <label className="text-xs text-muted-foreground font-mono block mb-2">RESULT</label>
                    <p className="font-mono text-sm text-neon-green break-all">{results.output}</p>
                  </div>

                  {/* Strength Analysis */}
                  {results.strength_analysis && (
                    <div className="p-4 bg-void border border-border">
                      <div className="flex items-center gap-2 mb-3">
                        <Shield className="w-4 h-4 text-cyan" />
                        <span className="text-xs text-cyan font-bold">STRENGTH ANALYSIS</span>
                      </div>
                      
                      <div className="space-y-2 text-xs">
                        <div className="flex justify-between">
                          <span className="text-muted-foreground">Algorithm</span>
                          <span className="text-white">{results.strength_analysis.algorithm}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-muted-foreground">Type</span>
                          <span className="text-white">{results.strength_analysis.type}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-muted-foreground">Security Level</span>
                          <Badge variant="outline" className={getStrengthColor(results.strength_analysis.security_level)}>
                            {results.strength_analysis.security_level}
                          </Badge>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-muted-foreground">Crack Time</span>
                          <span className="text-neon-yellow">{results.strength_analysis.crack_time}</span>
                        </div>
                        <div className="pt-2 border-t border-border">
                          <span className="text-muted-foreground">Use Case:</span>
                          <p className="text-white mt-1">{results.strength_analysis.use_case}</p>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <div className="h-full flex items-center justify-center text-center">
                  <div>
                    <Key className="w-12 h-12 text-muted-foreground mx-auto mb-4" />
                    <p className="text-sm text-muted-foreground">Select an algorithm and enter text to begin</p>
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
