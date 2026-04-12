import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import Sidebar from "../components/Sidebar";
import Header from "../components/Header";
import ToolCard from "../components/ToolCard";
import { ScrollArea } from "../components/ui/scroll-area";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

export default function Dashboard() {
  const [tools, setTools] = useState({});
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("all");
  const [stealthMode, setStealthMode] = useState(false);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  useEffect(() => {
    fetchTools();
  }, []);

  const fetchTools = async () => {
    try {
      const response = await axios.get(`${API}/tools/list`);
      setTools(response.data);
      setLoading(false);
    } catch (error) {
      console.error("Error fetching tools:", error);
      setLoading(false);
    }
  };

  const getAllTools = () => {
    const allTools = [];
    Object.entries(tools).forEach(([category, toolList]) => {
      toolList.forEach(tool => {
        allTools.push({ ...tool, category });
      });
    });
    return allTools;
  };

  const getFilteredTools = () => {
    let filtered = getAllTools();
    
    if (selectedCategory !== "all") {
      filtered = filtered.filter(tool => tool.category === selectedCategory);
    }
    
    if (searchQuery) {
      const query = searchQuery.toLowerCase();
      filtered = filtered.filter(tool => 
        tool.name.toLowerCase().includes(query) ||
        tool.description.toLowerCase().includes(query)
      );
    }
    
    return filtered;
  };

  const categoryLabels = {
    osint: "OSINT / RECONNAISSANCE",
    exploitation: "EXPLOITATION",
    stress: "STRESS TESTING",
    phishing: "PHISHING SIMULATION",
    advanced: "ADVANCED SECURITY SYSTEMS"
  };

  // Special tools that have dedicated pages
  const specialToolRoutes = {
    "deep-link-scanner": "/tool/deep-link-scanner",
    "vuln-simulator": "/tool/vuln-simulator",
    "ai-copilot": "/tool/ai-copilot",
    "threat-dashboard": "/tool/threat-dashboard",
    "encryption-lab": "/tool/encryption-lab",
    "control-center": "/tool/control-center",
    "fraud-detector": "/tool/fraud-detector",
    "file-scanner": "/tool/file-scanner",
    "behavior-analysis": "/tool/behavior-analysis"
  };

  const handleToolClick = (tool) => {
    if (specialToolRoutes[tool.id]) {
      navigate(specialToolRoutes[tool.id]);
    } else {
      navigate(`/tool/${tool.id}`);
    }
  };

  const getCategoryColor = (category) => {
    switch(category) {
      case 'osint': return 'bg-cyan';
      case 'exploitation': return 'bg-purple';
      case 'stress': return 'bg-neon-red';
      case 'advanced': return 'bg-neon-green';
      default: return 'bg-neon-yellow';
    }
  };

  return (
    <div className="flex h-screen bg-void" data-testid="dashboard">
      <Sidebar 
        selectedCategory={selectedCategory}
        setSelectedCategory={setSelectedCategory}
        tools={tools}
        categoryLabels={categoryLabels}
        stealthMode={stealthMode}
        setStealthMode={setStealthMode}
      />
      
      <div className="flex-1 flex flex-col md:ml-64">
        <Header 
          searchQuery={searchQuery}
          setSearchQuery={setSearchQuery}
          stealthMode={stealthMode}
        />
        
        <ScrollArea className="flex-1 p-6">
          <div className="max-w-7xl mx-auto">
            {/* Banner */}
            <div className="mb-8 p-6 border border-border bg-surface relative overflow-hidden" data-testid="welcome-banner">
              <div className="absolute inset-0 bg-gradient-to-r from-cyan/5 to-purple/5"></div>
              <div className="relative z-10">
                <h1 className="font-heading text-3xl sm:text-4xl font-black text-white mb-2">
                  YN <span className="text-cyan text-glow-cyan">CYBER</span> TOOLKIT
                </h1>
                <p className="text-muted-foreground text-sm font-mono">
                  ARGUS LITE // {getAllTools().length} SECURITY TOOLS LOADED // 
                  <span className={stealthMode ? "text-neon-green" : "text-neon-red"}> {stealthMode ? "STEALTH ACTIVE" : "NORMAL MODE"}</span>
                </p>
              </div>
            </div>

            {loading ? (
              <div className="flex items-center justify-center h-64">
                <div className="text-cyan animate-pulse-glow font-mono">LOADING MODULES...</div>
              </div>
            ) : selectedCategory === "all" && !searchQuery ? (
              // Show all categories
              Object.entries(tools).map(([category, toolList]) => (
                <div key={category} className="mb-8" data-testid={`category-${category}`}>
                  <div className="flex items-center gap-3 mb-4">
                    <div className={`w-2 h-2 ${getCategoryColor(category)}`}></div>
                    <h2 className="font-heading text-lg font-bold text-white tracking-wide">
                      {categoryLabels[category] || category.toUpperCase()}
                    </h2>
                    <span className="text-xs text-muted-foreground font-mono">({toolList.length})</span>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
                    {toolList.map((tool, idx) => (
                      <ToolCard 
                        key={tool.id}
                        tool={tool}
                        category={category}
                        index={idx}
                        onClick={() => handleToolClick(tool)}
                      />
                    ))}
                  </div>
                </div>
              ))
            ) : (
              // Show filtered results (category or search)
              <div className="mb-8">
                <div className="flex items-center gap-3 mb-4">
                  {searchQuery ? (
                    <>
                      <h2 className="font-heading text-lg font-bold text-white">
                        SEARCH RESULTS: "{searchQuery}"
                      </h2>
                      <span className="text-xs text-muted-foreground font-mono">({getFilteredTools().length} found)</span>
                    </>
                  ) : (
                    <>
                      <div className={`w-2 h-2 ${getCategoryColor(selectedCategory)}`}></div>
                      <h2 className="font-heading text-lg font-bold text-white tracking-wide">
                        {categoryLabels[selectedCategory] || selectedCategory.toUpperCase()}
                      </h2>
                      <span className="text-xs text-muted-foreground font-mono">({getFilteredTools().length})</span>
                    </>
                  )}
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
                  {getFilteredTools().map((tool, idx) => (
                    <ToolCard 
                      key={tool.id}
                      tool={tool}
                      category={tool.category}
                      index={idx}
                      onClick={() => handleToolClick(tool)}
                    />
                  ))}
                </div>
              </div>
            )}

            {/* Footer */}
            <div className="mt-12 pt-6 border-t border-border text-center">
              <p className="text-xs text-muted-foreground font-mono">
                YN CYBER TOOLKIT v2.0 // EDUCATIONAL PURPOSES ONLY // DO NOT USE ON UNAUTHORIZED SYSTEMS
              </p>
            </div>
          </div>
        </ScrollArea>
      </div>
    </div>
  );
}
