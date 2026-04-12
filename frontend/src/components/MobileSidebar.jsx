import { useNavigate } from "react-router-dom";
import { Shield, Eye, Terminal, Zap, Fish, LayoutGrid, X } from "lucide-react";
import { Button } from "./ui/button";
import { ScrollArea } from "./ui/scroll-area";

export default function MobileSidebar({ onClose }) {
  const navigate = useNavigate();

  const categories = [
    { id: "all", label: "ALL TOOLS", icon: LayoutGrid },
    { id: "osint", label: "OSINT", icon: Eye },
    { id: "exploitation", label: "EXPLOIT", icon: Terminal },
    { id: "stress", label: "STRESS", icon: Zap },
    { id: "phishing", label: "PHISHING", icon: Fish },
  ];

  const handleCategoryClick = (categoryId) => {
    navigate(`/?category=${categoryId}`);
    onClose();
  };

  return (
    <div className="h-full flex flex-col bg-void">
      {/* Header */}
      <div className="p-4 border-b border-border flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-cyan/10 border border-cyan/50 flex items-center justify-center">
            <Shield className="w-5 h-5 text-cyan" />
          </div>
          <div>
            <h1 className="font-heading text-base font-black text-white">
              YN<span className="text-cyan">TOOLKIT</span>
            </h1>
          </div>
        </div>
        <Button 
          variant="ghost" 
          size="icon" 
          onClick={onClose}
          className="text-muted-foreground hover:text-cyan"
        >
          <X className="w-5 h-5" />
        </Button>
      </div>

      {/* Navigation */}
      <ScrollArea className="flex-1 py-4">
        <nav className="px-3 space-y-1">
          {categories.map(cat => {
            const Icon = cat.icon;
            return (
              <button
                key={cat.id}
                onClick={() => handleCategoryClick(cat.id)}
                className="w-full flex items-center gap-3 px-3 py-3 text-left transition-all text-muted-foreground hover:text-white hover:bg-surface border-l-2 border-transparent hover:border-cyan"
              >
                <Icon className="w-4 h-4" />
                <span className="font-heading text-xs font-semibold tracking-wide">{cat.label}</span>
              </button>
            );
          })}
        </nav>
      </ScrollArea>

      {/* Footer */}
      <div className="p-4 border-t border-border">
        <p className="text-[10px] text-muted-foreground font-mono text-center">
          YN CYBER TOOLKIT v1.0
        </p>
      </div>
    </div>
  );
}
