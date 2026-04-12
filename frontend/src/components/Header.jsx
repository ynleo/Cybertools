import { useState } from "react";
import { Search, Menu, X, Shield, Bell, Settings } from "lucide-react";
import { Input } from "./ui/input";
import { Button } from "./ui/button";
import { Sheet, SheetContent, SheetTrigger } from "./ui/sheet";
import MobileSidebar from "./MobileSidebar";

export default function Header({ searchQuery, setSearchQuery, stealthMode }) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <header className="h-16 border-b border-border bg-void/80 backdrop-blur-md sticky top-0 z-30 flex items-center px-4 md:px-6" data-testid="header">
      {/* Mobile menu button */}
      <Sheet open={mobileMenuOpen} onOpenChange={setMobileMenuOpen}>
        <SheetTrigger asChild>
          <Button 
            variant="ghost" 
            size="icon" 
            className="md:hidden text-muted-foreground hover:text-cyan mr-2"
            data-testid="mobile-menu-button"
          >
            <Menu className="w-5 h-5" />
          </Button>
        </SheetTrigger>
        <SheetContent side="left" className="w-64 p-0 bg-void border-border">
          <MobileSidebar onClose={() => setMobileMenuOpen(false)} />
        </SheetContent>
      </Sheet>

      {/* Search */}
      <div className="flex-1 max-w-xl">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
          <Input
            type="text"
            placeholder="Search tools..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="pl-10 bg-surface border-border text-white font-mono text-sm h-9 focus:border-cyan"
            data-testid="search-input"
          />
        </div>
      </div>

      {/* Right side */}
      <div className="flex items-center gap-2 ml-4">
        {/* Status indicator */}
        <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 bg-surface border border-border">
          <div className={`w-2 h-2 rounded-full ${stealthMode ? 'bg-neon-green animate-pulse' : 'bg-cyan'}`}></div>
          <span className="text-[10px] font-mono text-muted-foreground uppercase tracking-wider">
            {stealthMode ? 'STEALTH' : 'ONLINE'}
          </span>
        </div>

        {/* Notifications */}
        <Button 
          variant="ghost" 
          size="icon" 
          className="text-muted-foreground hover:text-cyan h-9 w-9"
          data-testid="notifications-button"
        >
          <Bell className="w-4 h-4" />
        </Button>

        {/* Settings */}
        <Button 
          variant="ghost" 
          size="icon" 
          className="text-muted-foreground hover:text-cyan h-9 w-9"
          data-testid="settings-button"
        >
          <Settings className="w-4 h-4" />
        </Button>

        {/* User avatar */}
        <div className="w-8 h-8 bg-purple/20 border border-purple/50 flex items-center justify-center ml-2">
          <Shield className="w-4 h-4 text-purple" />
        </div>
      </div>
    </header>
  );
}
