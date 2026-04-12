import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { Shield, Eye, EyeOff, Lock, Mail, User, AlertTriangle, CheckCircle } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";

export default function LoginPage() {
  const [isLogin, setIsLogin] = useState(true);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [agreedToRules, setAgreedToRules] = useState(false);
  
  const { login, register } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    
    if (!agreedToRules) {
      setError("You must agree to the usage rules to continue.");
      return;
    }
    
    setLoading(true);
    
    let result;
    if (isLogin) {
      result = await login(email, password);
    } else {
      result = await register(email, password, name);
    }
    
    setLoading(false);
    
    if (result.success) {
      navigate("/");
    } else {
      setError(result.error);
    }
  };

  return (
    <div className="min-h-screen bg-void grid-pattern flex" data-testid="login-page">
      {/* Left side - Security Notice */}
      <div className="hidden lg:flex lg:w-1/2 p-12 flex-col justify-between border-r border-border">
        <div>
          <div className="flex items-center gap-3 mb-8">
            <div className="w-12 h-12 bg-cyan/10 border border-cyan/50 flex items-center justify-center">
              <Shield className="w-7 h-7 text-cyan" />
            </div>
            <div>
              <h1 className="font-heading text-2xl font-black text-white">
                YN <span className="text-cyan">CYBER</span> TOOLKIT
              </h1>
              <p className="text-xs text-muted-foreground font-mono">ARGUS LITE // Educational Security Lab</p>
            </div>
          </div>

          {/* Important Notice */}
          <div className="bg-surface border border-border p-6 mb-6">
            <div className="flex items-center gap-2 mb-4">
              <AlertTriangle className="w-5 h-5 text-neon-yellow" />
              <h2 className="font-heading text-lg font-bold text-white">Important Notice</h2>
            </div>
            <p className="text-sm text-muted-foreground mb-4">
              This toolkit is designed for:
            </p>
            <ul className="space-y-2 text-sm">
              <li className="flex items-center gap-2 text-muted-foreground">
                <CheckCircle className="w-4 h-4 text-cyan" />
                Network Diagnostic Tools
              </li>
              <li className="flex items-center gap-2 text-muted-foreground">
                <CheckCircle className="w-4 h-4 text-cyan" />
                Educational Simulations
              </li>
              <li className="flex items-center gap-2 text-muted-foreground">
                <CheckCircle className="w-4 h-4 text-cyan" />
                Authorized Security Testing Only
              </li>
            </ul>
          </div>

          {/* Usage Rules */}
          <div className="bg-surface border border-neon-red/30 p-6 mb-6">
            <h3 className="font-heading text-sm font-bold text-neon-red mb-3">Usage Rules</h3>
            <p className="text-sm text-muted-foreground mb-3">
              You agree to use this toolkit only on:
            </p>
            <ul className="space-y-1 text-xs text-muted-foreground">
              <li>• Systems you own</li>
              <li>• Systems you have explicit permission to test</li>
              <li>• Controlled learning environments</li>
            </ul>
            <p className="text-xs text-neon-red mt-3 font-mono">
              Unauthorized scanning or misuse is strictly prohibited.
            </p>
          </div>

          {/* Security Enforcement */}
          <div className="bg-surface border border-border p-6">
            <h3 className="font-heading text-sm font-bold text-white mb-3">Security Enforcement</h3>
            <ul className="space-y-2 text-xs text-muted-foreground">
              <li className="flex items-start gap-2">
                <Lock className="w-3 h-3 text-purple mt-0.5" />
                Access may be restricted due to suspicious or unauthorized activity
              </li>
              <li className="flex items-start gap-2">
                <Lock className="w-3 h-3 text-purple mt-0.5" />
                Activity is logged for security and compliance monitoring
              </li>
              <li className="flex items-start gap-2">
                <Lock className="w-3 h-3 text-purple mt-0.5" />
                Failed login attempts may result in temporary account lockout
              </li>
            </ul>
          </div>
        </div>

        <p className="text-xs text-muted-foreground font-mono">
          "Security tools must protect both the user and the systems being tested."
        </p>
      </div>

      {/* Right side - Login Form */}
      <div className="flex-1 flex items-center justify-center p-8">
        <div className="w-full max-w-md">
          {/* Mobile logo */}
          <div className="lg:hidden flex items-center gap-3 mb-8 justify-center">
            <div className="w-10 h-10 bg-cyan/10 border border-cyan/50 flex items-center justify-center">
              <Shield className="w-6 h-6 text-cyan" />
            </div>
            <h1 className="font-heading text-xl font-black text-white">
              YN<span className="text-cyan">TOOLKIT</span>
            </h1>
          </div>

          <div className="bg-surface border border-border p-8">
            <h2 className="font-heading text-xl font-bold text-white mb-2">
              {isLogin ? "Access Terminal" : "Create Account"}
            </h2>
            <p className="text-sm text-muted-foreground mb-6">
              {isLogin ? "Enter your credentials to continue" : "Register to access the toolkit"}
            </p>

            {error && (
              <div className="bg-neon-red/10 border border-neon-red/30 p-3 mb-6">
                <p className="text-sm text-neon-red font-mono">{error}</p>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {!isLogin && (
                <div>
                  <Label htmlFor="name" className="text-xs text-muted-foreground font-mono uppercase tracking-wider">
                    Name
                  </Label>
                  <div className="relative mt-1">
                    <User className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
                    <Input
                      id="name"
                      type="text"
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder="Your name"
                      className="pl-10 bg-void border-border text-white font-mono"
                      required={!isLogin}
                      data-testid="name-input"
                    />
                  </div>
                </div>
              )}

              <div>
                <Label htmlFor="email" className="text-xs text-muted-foreground font-mono uppercase tracking-wider">
                  Email
                </Label>
                <div className="relative mt-1">
                  <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
                  <Input
                    id="email"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="user@example.com"
                    className="pl-10 bg-void border-border text-white font-mono"
                    required
                    data-testid="email-input"
                  />
                </div>
              </div>

              <div>
                <Label htmlFor="password" className="text-xs text-muted-foreground font-mono uppercase tracking-wider">
                  Password
                </Label>
                <div className="relative mt-1">
                  <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
                  <Input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="pl-10 pr-10 bg-void border-border text-white font-mono"
                    required
                    data-testid="password-input"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-white"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              {/* Agreement checkbox */}
              <div className="flex items-start gap-3 p-3 bg-void border border-border">
                <input
                  type="checkbox"
                  id="agree"
                  checked={agreedToRules}
                  onChange={(e) => setAgreedToRules(e.target.checked)}
                  className="mt-1 accent-cyan"
                  data-testid="agree-checkbox"
                />
                <label htmlFor="agree" className="text-xs text-muted-foreground">
                  I agree to use this toolkit only on authorized systems and understand that misuse may result in account restriction.
                </label>
              </div>

              <Button
                type="submit"
                disabled={loading}
                className="w-full btn-cyber"
                data-testid="submit-button"
              >
                {loading ? "AUTHENTICATING..." : isLogin ? "LOGIN" : "CREATE ACCOUNT"}
              </Button>
            </form>

            <div className="mt-6 text-center">
              <button
                onClick={() => {
                  setIsLogin(!isLogin);
                  setError("");
                }}
                className="text-sm text-cyan hover:text-cyan/80 font-mono"
                data-testid="toggle-auth-mode"
              >
                {isLogin ? "Need an account? Register" : "Already have an account? Login"}
              </button>
            </div>
          </div>

          {/* Mobile notice */}
          <div className="lg:hidden mt-6 p-4 bg-surface border border-neon-yellow/30">
            <p className="text-xs text-neon-yellow font-mono text-center">
              For educational and authorized testing only
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
