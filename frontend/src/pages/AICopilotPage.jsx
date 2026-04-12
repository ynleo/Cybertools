import { useState, useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { 
  ArrowLeft, Bot, Send, Shield, AlertTriangle, Info, Loader2
} from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { ScrollArea } from "../components/ui/scroll-area";
import { Badge } from "../components/ui/badge";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function AICopilotPage() {
  const navigate = useNavigate();
  const [messages, setMessages] = useState([{
    type: 'ai',
    content: {
      answer: "Hello! I'm your Security AI Copilot. Ask me anything about cybersecurity!",
      suggested_questions: [
        "What is phishing?",
        "How do hackers steal passwords?",
        "How can I protect my accounts?",
        "Is this link safe?",
        "What is ransomware?"
      ]
    }
  }]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const scrollRef = useRef(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const sendMessage = async (question = input) => {
    if (!question.trim()) return;

    const userMessage = { type: 'user', content: question };
    setMessages(prev => [...prev, userMessage]);
    setInput("");
    setLoading(true);

    try {
      const response = await axios.post(`${API}/ai-copilot/ask`, {
        question: question.trim()
      }, { withCredentials: true });
      
      setMessages(prev => [...prev, { type: 'ai', content: response.data.response }]);
    } catch (error) {
      setMessages(prev => [...prev, { 
        type: 'ai', 
        content: { answer: "I encountered an error. Please try again.", risk_level: "ERROR" } 
      }]);
    } finally {
      setLoading(false);
    }
  };

  const getRiskColor = (level) => {
    const colors = {
      CRITICAL: "border-neon-red text-neon-red",
      HIGH: "border-orange-500 text-orange-500",
      MEDIUM: "border-neon-yellow text-neon-yellow",
      LOW: "border-neon-green text-neon-green",
      INFO: "border-cyan text-cyan"
    };
    return colors[level] || colors.INFO;
  };

  return (
    <div className="min-h-screen bg-void grid-pattern flex flex-col" data-testid="ai-copilot-page">
      <div className="border-b border-border bg-void/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-4xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="icon" onClick={() => navigate('/')} className="text-muted-foreground hover:text-cyan">
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <div>
              <h1 className="font-heading text-xl font-bold text-white flex items-center gap-2">
                <Bot className="w-5 h-5 text-cyan" />
                Security AI Copilot
              </h1>
              <p className="text-xs text-muted-foreground font-mono">Cybersecurity education assistant</p>
            </div>
          </div>
          <Badge variant="outline" className="border-cyan text-cyan">AI POWERED</Badge>
        </div>
      </div>

      <div className="flex-1 max-w-4xl mx-auto w-full px-4 py-6 flex flex-col">
        <ScrollArea ref={scrollRef} className="flex-1 mb-4">
          <div className="space-y-4">
            {messages.map((msg, idx) => (
              <div key={idx} className={`flex ${msg.type === 'user' ? 'justify-end' : 'justify-start'}`}>
                {msg.type === 'user' ? (
                  <div className="max-w-[80%] p-4 bg-cyan/20 border border-cyan/50 text-white">
                    <p className="text-sm">{msg.content}</p>
                  </div>
                ) : (
                  <div className="max-w-[80%] p-4 bg-surface border border-border">
                    <div className="flex items-start gap-3">
                      <Bot className="w-5 h-5 text-cyan flex-shrink-0 mt-1" />
                      <div className="space-y-3">
                        <p className="text-sm text-white">{msg.content.answer}</p>
                        
                        {msg.content.explanation && (
                          <div className="p-3 bg-void border border-border">
                            <div className="flex items-center gap-2 mb-2">
                              <Info className="w-3 h-3 text-purple" />
                              <span className="text-xs text-purple font-bold">EXPLANATION</span>
                            </div>
                            <p className="text-xs text-muted-foreground">{msg.content.explanation}</p>
                          </div>
                        )}
                        
                        {msg.content.prevention && (
                          <div className="p-3 bg-void border border-border">
                            <div className="flex items-center gap-2 mb-2">
                              <Shield className="w-3 h-3 text-neon-green" />
                              <span className="text-xs text-neon-green font-bold">PREVENTION</span>
                            </div>
                            <ul className="space-y-1">
                              {msg.content.prevention.map((tip, i) => (
                                <li key={i} className="text-xs text-muted-foreground flex items-start gap-2">
                                  <span className="text-cyan">•</span>
                                  {tip}
                                </li>
                              ))}
                            </ul>
                          </div>
                        )}
                        
                        {msg.content.risk_level && msg.content.risk_level !== "INFO" && (
                          <Badge variant="outline" className={getRiskColor(msg.content.risk_level)}>
                            Risk: {msg.content.risk_level}
                          </Badge>
                        )}
                        
                        {msg.content.suggested_questions && (
                          <div className="pt-2">
                            <p className="text-xs text-muted-foreground mb-2">Try asking:</p>
                            <div className="flex flex-wrap gap-2">
                              {msg.content.suggested_questions.map((q, i) => (
                                <button
                                  key={i}
                                  onClick={() => sendMessage(q)}
                                  className="px-3 py-1 text-xs bg-cyan/10 border border-cyan/30 text-cyan hover:bg-cyan/20 transition-colors"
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
              <div className="flex justify-start">
                <div className="p-4 bg-surface border border-border">
                  <div className="flex items-center gap-2">
                    <Loader2 className="w-4 h-4 text-cyan animate-spin" />
                    <span className="text-sm text-muted-foreground">Thinking...</span>
                  </div>
                </div>
              </div>
            )}
          </div>
        </ScrollArea>

        {/* Input */}
        <div className="flex gap-2">
          <Input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about cybersecurity..."
            className="bg-void border-border text-white font-mono text-sm"
            onKeyDown={(e) => e.key === 'Enter' && sendMessage()}
            disabled={loading}
          />
          <Button onClick={() => sendMessage()} disabled={loading} className="btn-cyber px-6">
            <Send className="w-4 h-4" />
          </Button>
        </div>
      </div>
    </div>
  );
}
