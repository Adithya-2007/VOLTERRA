import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { ArrowRight, BatteryCharging, Cpu, ShieldCheck, Zap } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { Button, Input, Select } from "@/components/ui/primitives";
import { ApiError } from "@/lib/api";

const DEMO_ACCOUNTS = [
  { role: "Judge Demo (Operator)", email: "judge@volterra.ai", pass: "VolterraJudge!2026", desc: "Explore dashboard, optimizer, telemetry & simulations (synthetic data)" },
  { role: "Station Operator", email: "operator@volterra.ai", pass: "VolterraOp!2026", desc: "Connaught Hub dispatch & battery operations" },
  { role: "Driver", email: "driver@volterra.ai", pass: "VolterraDrv!2026", desc: "Driver profile, vehicle compatibility & swap requests" },
];

export function LoginPage() {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("judge@volterra.ai");
  const [password, setPassword] = useState("VolterraJudge!2026");
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [role, setRole] = useState<"driver" | "operator">("driver");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
        toast.success("Authenticated to VOLTERRA Command Centre");
      } else {
        await register({ email, full_name: fullName, password, role, phone });
        toast.success("Account registered successfully");
      }
      navigate("/");
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Authentication failed";
      toast.error(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#080C12] flex flex-col lg:flex-row">
      {/* Left Brand Panel */}
      <div className="lg:w-[54%] relative overflow-hidden border-b lg:border-b-0 lg:border-r border-slate-400/[0.12] bg-[#0A0F17] tech-grid p-8 sm:p-12 lg:p-16 flex flex-col justify-between">
        <div className="flex items-center gap-3">
          <div className="h-9 w-9 rounded-md bg-cyan-400/15 border border-cyan-400/35 flex items-center justify-center text-cyan-300">
            <Zap className="h-5 w-5" />
          </div>
          <div>
            <span className="text-[16px] font-bold tracking-[0.16em] text-[#E6EDF5]">VOLTERRA</span>
            <p className="text-[11px] text-[#64748B] tracking-[0.04em]">
              HackSmart 2.0 · Battery Smart · Team ShinChan
            </p>
          </div>
        </div>

        <div className="my-12 lg:my-0 max-w-xl">
          <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded border border-cyan-500/25 bg-cyan-500/10 text-[11px] font-mono text-cyan-300 mb-6">
            RIGHT BATTERY · RIGHT DRIVER
          </div>
          <h1 className="text-3xl sm:text-4xl lg:text-[42px] font-semibold tracking-[-0.03em] leading-[1.12] text-[#E6EDF5]">
            Every battery.
            <br />
            The right driver.
            <br />
            <span className="text-cyan-400">The right time.</span>
          </h1>
          <p className="mt-5 text-[15px] leading-relaxed text-[#94A3B8]">
            Precision energy allocation combining hard BMS safety filtering, Google OR-Tools
            CP-SAT global optimization, and transparent explainability for urban EV swap networks.
          </p>

          <div className="mt-8 grid grid-cols-1 sm:grid-cols-3 gap-3">
            {[
              { icon: ShieldCheck, title: "7 Safety Gates", desc: "Hard-filtered before solver" },
              { icon: Cpu, title: "CP-SAT Solver", desc: "Global optimal assignment" },
              { icon: BatteryCharging, title: "Explainable AI", desc: "Auditable rejection logs" },
            ].map((f) => (
              <div
                key={f.title}
                className="p-3.5 rounded-lg bg-[#101620]/90 border border-slate-400/[0.12]"
              >
                <f.icon className="h-4 w-4 text-cyan-400 mb-2" />
                <p className="text-[13px] font-semibold text-[#E6EDF5]">{f.title}</p>
                <p className="text-[11.5px] text-[#64748B] mt-0.5">{f.desc}</p>
              </div>
            ))}
          </div>
        </div>

        <p className="text-[11.5px] text-[#64748B]">
          Demo environment uses realistic synthetic NCR station data. No live Battery Smart API integration claimed.
        </p>
      </div>

      {/* Right Auth Panel */}
      <div className="flex-1 flex items-center justify-center p-6 sm:p-10 lg:p-14">
        <div className="w-full max-w-md space-y-6">
          <div>
            <h2 className="text-xl font-semibold tracking-[-0.02em] text-[#E6EDF5]">
              {mode === "login" ? "Sign in to VOLTERRA" : "Create operator or driver account"}
            </h2>
            <p className="text-[13px] text-[#94A3B8] mt-1">
              {mode === "login"
                ? "Enter credentials or pick a seeded demo role below."
                : "Admin accounts are provisioned internally; self-register as Operator or Driver."}
            </p>
          </div>

          <div className="grid grid-cols-2 p-1 rounded-md bg-[#101620] border border-slate-400/[0.12]">
            {(["login", "register"] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setMode(m)}
                className={`py-1.5 text-[12.5px] font-medium rounded transition-colors cursor-pointer ${
                  mode === m
                    ? "bg-[#1A2435] text-[#E6EDF5]"
                    : "text-[#64748B] hover:text-[#CBD5E1]"
                }`}
              >
                {m === "login" ? "Sign In" : "Register"}
              </button>
            ))}
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <>
                <div className="space-y-1.5">
                  <label className="text-[12px] font-medium text-[#CBD5E1]">Full Name</label>
                  <Input
                    required
                    placeholder="e.g. Ananya Sharma"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1.5">
                    <label className="text-[12px] font-medium text-[#CBD5E1]">Role</label>
                    <Select value={role} onChange={(e) => setRole(e.target.value as "driver" | "operator")}>
                      <option value="driver">Driver</option>
                      <option value="operator">Station Operator</option>
                    </Select>
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-[12px] font-medium text-[#CBD5E1]">Phone</label>
                    <Input
                      placeholder="+91-98xxx-xxxxx"
                      value={phone}
                      onChange={(e) => setPhone(e.target.value)}
                    />
                  </div>
                </div>
              </>
            )}

            <div className="space-y-1.5">
              <label className="text-[12px] font-medium text-[#CBD5E1]" htmlFor="auth-email">
                Email Address
              </label>
              <Input
                id="auth-email"
                type="email"
                required
                autoComplete="email"
                placeholder="operator@volterra.ai"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-[12px] font-medium text-[#CBD5E1]" htmlFor="auth-password">
                Password
              </label>
              <Input
                id="auth-password"
                type="password"
                required
                minLength={mode === "register" ? 8 : 1}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>

            <Button type="submit" className="w-full h-10" disabled={submitting}>
              {submitting
                ? "Authenticating..."
                : mode === "login"
                ? "Enter Command Centre"
                : "Create Account"}
              <ArrowRight className="h-4 w-4" />
            </Button>
          </form>

          {mode === "login" && (
            <div className="space-y-2 pt-2 border-t border-slate-400/[0.10]">
              <p className="text-[11px] font-medium uppercase tracking-[0.06em] text-[#64748B]">
                Seeded Demo Accounts
              </p>
              <div className="space-y-1.5">
                {DEMO_ACCOUNTS.map((acc) => (
                  <button
                    key={acc.email}
                    type="button"
                    onClick={() => {
                      setEmail(acc.email);
                      setPassword(acc.pass);
                    }}
                    className="w-full px-3 py-2 rounded-md bg-[#101620] border border-slate-400/[0.12] hover:border-cyan-400/40 text-left flex items-center justify-between transition-colors cursor-pointer"
                  >
                    <div>
                      <span className="text-[12.5px] font-semibold text-[#E6EDF5]">{acc.role}</span>
                      <span className="text-[11.5px] text-[#64748B] ml-2 font-mono">{acc.email}</span>
                      <p className="text-[11px] text-[#64748B]">{acc.desc}</p>
                    </div>
                    <span className="text-[11px] text-cyan-400 font-medium">Fill</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
