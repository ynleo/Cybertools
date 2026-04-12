import { useState, useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { updateToolStats } from "../utils/statsTracker";
import { 
  ArrowLeft, Bot, Send, Shield, AlertTriangle, Info, Loader2,
  MessageSquarePlus, Sparkles, ShieldAlert
} from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { ScrollArea } from "../components/ui/scroll-area";
import { Badge } from "../components/ui/badge";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

function generateSessionId() {
  return `copilot-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export default function AICopilotPage() {
  const navigate = useNavigate();
  const [sessionId, setSessionId] = useState(() => generateSessionId());
  const [messages, setMessages] = useState([{
    type: 'ai',
    content: {
      answer: "I'm ARGUS — your Security AI Copilot, powered by GPT-5.2. Ask me anything about cybersecurity, threats, vulnerabilities, or how to protect yourself online.",
      risk_level: "INFO",
      suggested_questions: [
        "What is phishing and how do I detect it?",
        "How does SQL injection work?",
        "What is ransomware?",
        "How can I protect my accounts?",
        "Explain OWASP Top 10"
      ]
    }
  }]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const scrollRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    if (scrollRef.current) {
      const el = scrollRef.current.querySelector('[data-radix-scroll-area-viewport]');
      if (el) el.scrollTop = el.scrollHeight;
    }
  }, [messages]);

  const sendMessage = async (question = input) => {
    if (!question.trim() || loading) return;

    const userMessage = { type: 'user', content: question };
    setMessages(prev => [...prev, userMessage]);
    setInput("");
    setLoading(true);

    try {
      const response = await axios.post(`${API}/ai-copilot/ask`, {
        question: question.trim(),
        session_id: sessionId
      }, { withCredentials: true });
      
      setMessages(prev => [...prev, { type: 'ai', content: response.data.response }]);
      updateToolStats("ai-copilot");
    } catch (error) {
      setMessages(prev => [...prev, { 
        type: 'ai', 
        content: { answer: "I encountered an error. Please try again.", risk_level: "ERROR" } 
      }]);
    } finally {
      setLoading(false);
      inputRef.current?.focus();
    }
  };

  const startNewSession = () => {
    setSessionId(generateSessionId());
    setMessages([{
      type: 'ai',
      content: {
        answer: "New session started. I'm ARGUS — your Security AI Copilot. What would you like to know about cybersecurity?",
        risk_level: "INFO",
        suggested_questions: [
          "What is phishing and how do I detect it?",
          "How does SQL injection work?",
          "What is ransomware?",
          "How can I protect my accounts?",
          "Explain OWASP Top 10"
        ]
      }
    }]);
  };

  const getRiskColor = (level) => {
    const colors = {
      CRITICAL: "border-neon-red text-neon-red",
      HIGH: "border-orange-500 text-orange-500",
      MEDIUM: "border-neon-yellow text-neon-yellow",
      LOW: "border-neon-green text-neon-green",
      INFO: "border-cyan text-cyan",
      ERROR: "border-neon-red text-neon-red"
    };
    return colors[level] || colors.INFO;
  };

  const getRiskIcon = (level) => {
    if (level === "CRITICAL" || level === "HIGH") return <ShieldAlert className="w-3 h-3" />;
    if (level === "MEDIUM") return <AlertTriangle className="w-3 h-3" />;
    return <Shield className="w-3 h-3" />;
  };

  // Format markdown-like text into basic styled elements
  const formatAnswer = (text) => {
    if (!text) return null;
    const parts = text.split('\n');
    return parts.map((line, i) => {
      const trimmed = line.trim();
      if (!trimmed) return <br key={i} />;

      // Bold headers (lines starting with **)
      if (trimmed.startsWith('**') && trimmed.endsWith('**')) {
        return <p key={i} className="font-bold text-cyan mt-3 mb-1">{trimmed.replace(/\*\*/g, '')}</p>;
      }
      // Numbered/bulleted list items
      if (/^(\d+[\.\)]|-|\*|•)\s/.test(trimmed)) {
        const content = trimmed.replace(/^(\d+[\.\)]|-|\*|•)\s*/, '');
        return (
          <div key={i} className="flex items-start gap-2 ml-2 mb-0.5">
            <span className="text-cyan mt-0.5 text-xs">&#x25B8;</span>
            <span className="text-sm text-white/90">{formatInlineBold(content)}</span>
          </div>
        );
      }
      // Regular paragraph
      return <p key={i} className="text-sm text-white/90 mb-1">{formatInlineBold(trimmed)}</p>;
    });
  };

  const formatInlineBold = (text) => {
    const parts = text.split(/(\*\*[^*]+\*\*)/g);
    return parts.map((part, i) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        return <strong key={i} className="text-white font-semibold">{part.slice(2, -2)}</strong>;
      }
      return part;
    });
  };

  return (
    <div className="min-h-screen bg-void grid-pattern flex flex-col" data-testid="ai-copilot-page">
      <div className="border-b border-border bg-void/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-4xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="icon" onClick={() => navigate('/')} className="text-muted-foreground hover:text-cyan" data-testid="copilot-back-btn">
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <div>
              <h1 className="font-heading text-xl font-bold text-white flex items-center gap-2">
                <Bot className="w-5 h-5 text-cyan" />
                Security AI Copilot
              </h1>
              <p className="text-xs text-muted-foreground font-mono">ARGUS // GPT-5.2 Powered</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Button 
              variant="outline" 
              size="sm" 
              onClick={startNewSession}
              className="border-cyan/50 text-cyan hover:bg-cyan/10 text-xs"
              data-testid="new-session-btn"
            >
              <MessageSquarePlus className="w-3.5 h-3.5 mr-1.5" />
              New Chat
            </Button>
            <Badge variant="outline" className="border-cyan text-cyan">
              <Sparkles className="w-3 h-3 mr-1" /> AI POWERED
            </Badge>
          </div>
        </div>
      </div>

      <div className="flex-1 max-w-4xl mx-auto w-full px-4 py-6 flex flex-col min-h-0">
        <ScrollArea ref={scrollRef} className="flex-1 mb-4" data-testid="chat-scroll-area">
          <div className="space-y-4 pb-4">
            {messages.map((msg, idx) => (
              <div key={idx} className={`flex ${msg.type === 'user' ? 'justify-end' : 'justify-start'}`} data-testid={`chat-msg-${idx}`}>
                {msg.type === 'user' ? (
                  <div className="max-w-[80%] p-4 bg-cyan/15 border border-cyan/40 text-white" data-testid="user-message">
                    <p className="text-sm">{msg.content}</p>
                  </div>
                ) : (
                  <div className="max-w-[85%] p-4 bg-surface border border-border" data-testid="ai-message">
                    <div className="flex items-start gap-3">
                      <div className="w-7 h-7 border border-cyan/50 bg-cyan/10 flex items-center justify-center flex-shrink-0 mt-0.5">
                        <Bot className="w-4 h-4 text-cyan" />
                      </div>
                      <div className="space-y-3 flex-1 min-w-0">
                        <div className="leading-relaxed">{formatAnswer(msg.content.answer)}</div>
                        
                        {msg.content.prevention && msg.content.prevention.length > 0 && (
                          <div className="p-3 bg-void border border-neon-green/20">
                            <div className="flex items-center gap-2 mb-2">
                              <Shield className="w-3 h-3 text-neon-green" />
                              <span className="text-[10px] text-neon-green font-bold font-mono tracking-wider">PREVENTION / RECOMMENDATIONS</span>
                            </div>
                            <ul className="space-y-1">
                              {msg.content.prevention.map((tip, i) => (
                                <li key={i} className="text-xs text-muted-foreground flex items-start gap-2">
                                  <span className="text-neon-green mt-0.5">&#x25B8;</span>
                                  {tip}
                                </li>
                              ))}
                            </ul>
                          </div>
                        )}
                        
                        {msg.content.risk_level && msg.content.risk_level !== "INFO" && (
                          <Badge variant="outline" className={`${getRiskColor(msg.content.risk_level)} text-[10px]`} data-testid="risk-badge">
                            {getRiskIcon(msg.content.risk_level)}
                            <span className="ml-1">RISK: {msg.content.risk_level}</span>
                          </Badge>
                        )}
                        
                        {msg.content.suggested_questions && (
                          <div className="pt-2">
                            <p className="text-[10px] text-muted-foreground mb-2 font-mono">TRY ASKING:</p>
                            <div className="flex flex-wrap gap-1.5">
                              {msg.content.suggested_questions.map((q, i) => (
                                <button
                                  key={i}
                                  onClick={() => sendMessage(q)}
                                  className="px-2.5 py-1 text-[11px] bg-cyan/10 border border-cyan/25 text-cyan hover:bg-cyan/20 hover:border-cyan/50 transition-colors font-mono"
                                  data-testid={`suggested-q-${i}`}
                                >
                                  {q}
                                </button>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            ))}
            
            {loading && (
              <div className="flex justify-start" data-testid="loading-indicator">
                <div className="p-4 bg-surface border border-border">
                  <div className="flex items-center gap-3">
                    <div className="w-7 h-7 border border-cyan/50 bg-cyan/10 flex items-center justify-center">
                      <Loader2 className="w-4 h-4 text-cyan animate-spin" />
                    </div>
                    <div>
                      <span className="text-sm text-cyan font-mono animate-pulse">ARGUS is analyzing...</span>
                      <div className="flex gap-1 mt-1">
                        <div className="w-1 h-1 bg-cyan rounded-full animate-bounce" style={{animationDelay: "0ms"}}></div>
                        <div className="w-1 h-1 bg-cyan rounded-full animate-bounce" style={{animationDelay: "150ms"}}></div>
                        <div className="w-1 h-1 bg-cyan rounded-full animate-bounce" style={{animationDelay: "300ms"}}></div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        </ScrollArea>

        {/* Input */}
        <div className="flex gap-2" data-testid="copilot-input-area">
          <Input
            ref={inputRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask ARGUS about cybersecurity..."
            className="bg-void border-border text-white font-mono text-sm"
            onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && sendMessage()}
            disabled={loading}
            data-testid="copilot-input"
          />
          <Button 
            onClick={() => sendMessage()} 
            disabled={loading || !input.trim()} 
            className="btn-cyber px-6"
            data-testid="copilot-send-btn"
          >
            <Send className="w-4 h-4" />
          </Button>
        </div>
      </div>
    </div>
  );
}
