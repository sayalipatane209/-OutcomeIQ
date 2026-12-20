import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ArrowRight, KeyRound, Lock, Mail, ShieldAlert, Sparkles } from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { Badge, Button, Card, CardBody, Input } from "@/components/ui/Primitives";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { api, extractErrorMessage } from "@/services/api";

const loginSchema = z.object({
  email: z.string().email("Enter a valid institutional email address."),
  password: z.string().min(4, "Password must be at least 4 characters."),
});

type LoginForm = z.infer<typeof loginSchema>;

const DEMO_ACCOUNTS = [
  { role: "Administrator", email: "admin@outcomeiq.edu", badge: "Full Control" },
  { role: "HOD (CSE)", email: "hod.cse@outcomeiq.edu", badge: "Approve & Oversight" },
  { role: "Faculty (ML)", email: "faculty.ml@outcomeiq.edu", badge: "Course & OCR" },
];

export const LoginPage: React.FC = () => {
  const { login, user } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const [demoEnabled, setDemoEnabled] = useState(false);

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });

  useEffect(() => {
    if (user) navigate("/dashboard", { replace: true });
  }, [user, navigate]);

  useEffect(() => {
    api.get("/auth/demo-status").then((res) => {
      setDemoEnabled(Boolean(res.data?.demo_enabled));
    }).catch(() => setDemoEnabled(false));
  }, []);

  const onSubmit = async (values: LoginForm) => {
    try {
      await login(values.email, values.password);
      toast("Welcome back", "Signed in to OutcomeIQ.", "success");
      navigate("/dashboard", { replace: true });
    } catch (err) {
      toast("Sign in failed", extractErrorMessage(err), "error");
    }
  };

  const fillDemo = (email: string) => {
    setValue("email", email);
    setValue("password", "OutcomeIQ@2026");
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-[#F8FAFC] dark:bg-[#0F172A]">
      {/* Left Institutional Brand Showcase */}
      <div className="hidden lg:flex flex-col justify-between p-12 bg-slate-950 text-white relative overflow-hidden">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(79,70,229,0.28),transparent_55%),radial-gradient(circle_at_bottom_left,rgba(124,58,237,0.22),transparent_50%)]" />
        <div className="relative z-10">
          <div className="inline-flex items-center gap-2 rounded-full border border-indigo-400/30 bg-indigo-500/10 px-3 py-1 text-xs font-medium text-indigo-300 mb-8">
            <Sparkles className="w-3.5 h-3.5" /> AMGOI Kolhapur &bull; Dept. of CSE (2026–27)
          </div>
          <h1 className="font-display text-4xl font-bold tracking-tight leading-tight">
            Transforming Academic Data into{" "}
            <span className="text-indigo-400">Intelligent Outcomes</span>
          </h1>
          <p className="mt-4 text-slate-300 text-sm leading-relaxed max-w-lg">
            AI-Based CO-PO Mapping System powered by R Analytics, OpenCV + Tesseract OCR, Machine Learning predictive risk scoring, and automated PDF/Excel attainment reporting.
          </p>
        </div>

        <div className="relative z-10 grid grid-cols-2 gap-4 pt-8 border-t border-slate-800/80">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <p className="text-xs text-slate-400">Analytics Engine</p>
            <p className="text-sm font-semibold mt-1">R Plumber + quanteda + text2vec</p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <p className="text-xs text-slate-400">ML & OCR Pipeline</p>
            <p className="text-sm font-semibold mt-1">Random Forest + Tesseract v5</p>
          </div>
        </div>
      </div>

      {/* Right Sign-in Form */}
      <div className="flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md space-y-6">
          <div className="flex flex-col items-start">
            <BrandLogo />
            <h2 className="mt-6 font-display text-2xl font-bold text-slate-900 dark:text-white">
              Sign in to your account
            </h2>
            <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
              Access Outcome-Based Education workflows, R analytics, and reports.
            </p>
          </div>

          <Card>
            <CardBody>
              <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
                <div>
                  <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                    Institutional Email
                  </label>
                  <div className="relative">
                    <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                    <Input {...register("email")} type="email" placeholder="faculty.ml@outcomeiq.edu" className="pl-9" />
                  </div>
                  {errors.email && <p className="text-xs text-rose-500 mt-1">{errors.email.message}</p>}
                </div>

                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                      Password
                    </label>
                    <Link to="/forgot-password" className="text-xs font-medium text-indigo-600 hover:underline">
                      Forgot password?
                    </Link>
                  </div>
                  <div className="relative">
                    <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                    <Input {...register("password")} type="password" placeholder="Enter your password" className="pl-9" />
                  </div>
                  {errors.password && <p className="text-xs text-rose-500 mt-1">{errors.password.message}</p>}
                </div>

                <Button type="submit" className="w-full" loading={isSubmitting}>
                  Sign In <ArrowRight className="w-4 h-4" />
                </Button>
              </form>
            </CardBody>
          </Card>

          {demoEnabled && (
            <Card className="border-indigo-200/70 dark:border-indigo-900/50 bg-indigo-50/40 dark:bg-indigo-950/20">
              <CardBody className="p-4">
                <div className="flex items-center justify-between mb-2.5">
                  <span className="text-xs font-semibold text-indigo-900 dark:text-indigo-200 flex items-center gap-1.5">
                    <ShieldAlert className="w-3.5 h-3.5 text-indigo-600" /> Local Development Demo Accounts
                  </span>
                  <Badge variant="indigo">Dev Only</Badge>
                </div>
                <div className="space-y-1.5">
                  {DEMO_ACCOUNTS.map((acc) => (
                    <button
                      key={acc.email}
                      type="button"
                      onClick={() => fillDemo(acc.email)}
                      className="w-full flex items-center justify-between rounded-lg border border-indigo-200/60 dark:border-indigo-800/40 bg-white dark:bg-slate-900 px-3 py-2 text-left text-xs hover:border-indigo-400 transition-colors"
                    >
                      <div>
                        <span className="font-semibold text-slate-900 dark:text-white">{acc.role}</span>
                        <span className="block text-[11px] text-slate-500">{acc.email}</span>
                      </div>
                      <Badge variant="outline">{acc.badge}</Badge>
                    </button>
                  ))}
                </div>
              </CardBody>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
};

export const ForgotPasswordPage: React.FC = () => {
  const { toast } = useToast();
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [devToken, setDevToken] = useState<string | null>(null);

  const handleRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const { data } = await api.post("/auth/forgot-password", { email });
      toast("Reset request processed", data.message, "success");
      if (data.dev_reset_token) setDevToken(data.dev_reset_token);
    } catch (err) {
      toast("Request failed", extractErrorMessage(err), "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-[#F8FAFC] dark:bg-[#0F172A]">
      <div className="w-full max-w-md space-y-5">
        <BrandLogo />
        <Card>
          <CardBody>
            <h2 className="font-display text-xl font-bold mb-1">Forgot Password</h2>
            <p className="text-xs text-slate-500 mb-4">Enter your institutional email to generate a password reset token.</p>
            <form onSubmit={handleRequest} className="space-y-4">
              <Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="user@outcomeiq.edu" />
              <Button type="submit" className="w-full" loading={loading}>
                <KeyRound className="w-4 h-4" /> Send Reset Instructions
              </Button>
            </form>
            {devToken && (
              <div className="mt-4 rounded-lg bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 p-3 text-xs">
                <p className="font-semibold text-amber-900 dark:text-amber-200">Local Mode Reset Token:</p>
                <code className="block mt-1 break-all text-[11px]">{devToken}</code>
                <Link to={`/reset-password?token=${encodeURIComponent(devToken)}`} className="inline-block mt-2 text-indigo-600 font-medium hover:underline">
                  Proceed to Reset Password &rarr;
                </Link>
              </div>
            )}
            <Link to="/login" className="block text-center text-xs text-indigo-600 mt-4 hover:underline">
              Back to Sign In
            </Link>
          </CardBody>
        </Card>
      </div>
    </div>
  );
};

export const ResetPasswordPage: React.FC = () => {
  const { toast } = useToast();
  const navigate = useNavigate();
  const params = new URLSearchParams(window.location.search);
  const [token, setToken] = useState(params.get("token") || "");
  const [newPassword, setNewPassword] = useState("");
  const [loading, setLoading] = useState(false);

  const handleReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const { data } = await api.post("/auth/reset-password", { token, new_password: newPassword });
      toast("Password updated", data.message, "success");
      navigate("/login");
    } catch (err) {
      toast("Reset failed", extractErrorMessage(err), "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-[#F8FAFC] dark:bg-[#0F172A]">
      <div className="w-full max-w-md space-y-5">
        <BrandLogo />
        <Card>
          <CardBody>
            <h2 className="font-display text-xl font-bold mb-1">Reset Password</h2>
            <p className="text-xs text-slate-500 mb-4">Provide your reset token and choose a new password (min 8 chars).</p>
            <form onSubmit={handleReset} className="space-y-4">
              <Input required value={token} onChange={(e) => setToken(e.target.value)} placeholder="Reset token" />
              <Input type="password" required minLength={8} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="New password" />
              <Button type="submit" className="w-full" loading={loading}>
                Reset Password
              </Button>
            </form>
            <Link to="/login" className="block text-center text-xs text-indigo-600 mt-4 hover:underline">
              Back to Sign In
            </Link>
          </CardBody>
        </Card>
      </div>
    </div>
  );
};
