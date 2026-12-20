import React, { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Save, ShieldCheck, UserPlus } from "lucide-react";
import { Badge, Button, Card, CardBody, CardHeader, Input, Modal, Select } from "@/components/ui/Primitives";
import { useAuth } from "@/contexts/AuthContext";
import { useTheme } from "@/contexts/ThemeContext";
import { useToast } from "@/contexts/ToastContext";
import { api, extractErrorMessage } from "@/services/api";

export const AuditLogsPage: React.FC = () => {
  const { data: logs } = useQuery({ queryKey: ["audit-logs"], queryFn: async () => (await api.get("/audit-logs?limit=100")).data });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-display text-2xl font-bold">Security & Academic Audit Logs</h1>
        <p className="text-sm text-slate-500">Immutable record of logins, marks modifications, mapping approvals, attainment runs, and reports.</p>
      </div>
      <Card>
        <CardBody className="p-0 overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800">
              <tr>
                <th className="p-3 text-left">Timestamp</th>
                <th className="p-3 text-left">User</th>
                <th className="p-3 text-left">Action</th>
                <th className="p-3 text-left">Entity</th>
                <th className="p-3 text-left">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(logs || []).map((l: any) => (
                <tr key={l.id}>
                  <td className="p-3 font-mono text-[11px]">{l.created_at?.slice(0, 19).replace("T", " ")}</td>
                  <td className="p-3">{l.user_email || "System"}</td>
                  <td className="p-3"><Badge variant="indigo">{l.action}</Badge></td>
                  <td className="p-3">{l.entity_type} {l.entity_id ? `#${l.entity_id}` : ""}</td>
                  <td className="p-3 font-mono text-[11px] max-w-xs truncate">{JSON.stringify(l.details)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardBody>
      </Card>
    </div>
  );
};

export const SettingsPage: React.FC = () => {
  const { user, refreshUser } = useAuth();
  const { theme, setTheme } = useTheme();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const isAdmin = user?.role === "admin";
  const [profileForm, setProfileForm] = useState({
    full_name: user?.profile?.full_name || "",
    phone: user?.profile?.phone || "",
    designation: user?.profile?.designation || "",
  });
  const [userModal, setUserModal] = useState(false);
  const [newUser, setNewUser] = useState({
    email: "",
    password: "",
    role: "faculty",
    full_name: "",
    designation: "",
    department_id: 0,
  });

  const { data: settingsData } = useQuery({ queryKey: ["settings"], queryFn: async () => (await api.get("/settings")).data });
  const { data: policies } = useQuery({ queryKey: ["policies"], queryFn: async () => (await api.get("/policies")).data });
  const { data: depts } = useQuery({ queryKey: ["departments"], queryFn: async () => (await api.get("/departments")).data });

  useEffect(() => {
    if (newUser.department_id === 0 && depts?.length > 0) {
      setNewUser((prev) => ({ ...prev, department_id: depts[0].id }));
    }
  }, [depts, newUser.department_id]);
  const { data: usersList } = useQuery({
    queryKey: ["users-list"],
    queryFn: async () => (await api.get("/users")).data,
    enabled: isAdmin,
  });

  const activePolicy = (policies || []).find((p: any) => p.is_active) || policies?.[0];
  const [policyForm, setPolicyForm] = useState<any>(null);

  useEffect(() => {
    if (activePolicy && !policyForm) {
      setPolicyForm({ ...activePolicy });
    }
  }, [activePolicy, policyForm]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.patch("/profile", { ...profileForm, preferences: { theme } });
      await refreshUser();
      toast("Profile Updated", "Your profile and theme preferences have been saved.", "success");
    } catch (err) {
      toast("Save Failed", extractErrorMessage(err), "error");
    }
  };

  const handleSavePolicy = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!policyForm?.id) return;
    try {
      await api.patch(`/policies/${policyForm.id}`, policyForm);
      toast("Attainment Policy Updated", "New thresholds & weights applied to future R calculations.", "success");
      queryClient.invalidateQueries({ queryKey: ["policies"] });
    } catch (err) {
      toast("Policy Update Failed", extractErrorMessage(err), "error");
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/users", { ...newUser, department_id: Number(newUser.department_id) });
      toast("Account Created", `Created ${newUser.role} account for ${newUser.email}.`, "success");
      setUserModal(false);
      queryClient.invalidateQueries({ queryKey: ["users-list"] });
    } catch (err) {
      toast("Creation Failed", extractErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold">Settings, Policies & Account Administration</h1>
        <p className="text-sm text-slate-500">Configure user profile, theme, institutional OBE policies, and role-based user accounts.</p>
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        {/* Profile & Preferences */}
        <Card>
          <CardHeader><h3 className="text-sm font-semibold">My Profile & Preferences</h3></CardHeader>
          <CardBody>
            <form onSubmit={handleSaveProfile} className="space-y-3 text-xs">
              <div>
                <label className="font-medium block mb-1">Full Name</label>
                <Input value={profileForm.full_name} onChange={(e) => setProfileForm({ ...profileForm, full_name: e.target.value })} />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-medium block mb-1">Designation</label>
                  <Input value={profileForm.designation} onChange={(e) => setProfileForm({ ...profileForm, designation: e.target.value })} />
                </div>
                <div>
                  <label className="font-medium block mb-1">Phone</label>
                  <Input value={profileForm.phone} onChange={(e) => setProfileForm({ ...profileForm, phone: e.target.value })} />
                </div>
              </div>
              <div>
                <label className="font-medium block mb-1">Appearance Mode</label>
                <Select value={theme} onChange={(e) => setTheme(e.target.value as "light" | "dark")}>
                  <option value="light">Light Mode</option>
                  <option value="dark">Dark Mode</option>
                </Select>
              </div>
              <Button type="submit" size="sm"><Save className="w-3.5 h-3.5" /> Save Profile</Button>
            </form>
          </CardBody>
        </Card>

        {/* Institution Info */}
        <Card>
          <CardHeader><h3 className="text-sm font-semibold">Institution & System Status</h3></CardHeader>
          <CardBody className="space-y-2.5 text-xs">
            <p><span className="text-slate-500">Institution:</span> <strong>{settingsData?.institution?.institution_name}</strong></p>
            <p><span className="text-slate-500">Department:</span> <strong>{settingsData?.institution?.department_default}</strong></p>
            <p><span className="text-slate-500">Project Title:</span> {settingsData?.institution?.project_title}</p>
            <div className="flex gap-2 pt-2">
              <Badge variant="indigo">Env: {settingsData?.environment}</Badge>
              <Badge variant={settingsData?.storage?.cloud_connected ? "success" : "warning"}>
                {settingsData?.storage?.mode_label}
              </Badge>
            </div>
          </CardBody>
        </Card>
      </div>

      {/* Admin Editable Attainment Policy */}
      {policyForm && (
        <Card>
          <CardHeader>
            <div>
              <h3 className="text-sm font-semibold">Configurable Attainment Policy (Demo Settings)</h3>
              <p className="text-xs text-slate-500">Admins can adjust score thresholds, Level 1–3 cutoffs, and Direct/Indirect weights.</p>
            </div>
          </CardHeader>
          <CardBody>
            <form onSubmit={handleSavePolicy} className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div>
                <label className="font-medium block mb-1">Student Score Threshold %</label>
                <Input type="number" disabled={!isAdmin} value={policyForm.co_score_threshold_pct} onChange={(e) => setPolicyForm({ ...policyForm, co_score_threshold_pct: Number(e.target.value) })} />
              </div>
              <div>
                <label className="font-medium block mb-1">Level 3 Cutoff %</label>
                <Input type="number" disabled={!isAdmin} value={policyForm.level3_pct} onChange={(e) => setPolicyForm({ ...policyForm, level3_pct: Number(e.target.value) })} />
              </div>
              <div>
                <label className="font-medium block mb-1">Level 2 Cutoff %</label>
                <Input type="number" disabled={!isAdmin} value={policyForm.level2_pct} onChange={(e) => setPolicyForm({ ...policyForm, level2_pct: Number(e.target.value) })} />
              </div>
              <div>
                <label className="font-medium block mb-1">Level 1 Cutoff %</label>
                <Input type="number" disabled={!isAdmin} value={policyForm.level1_pct} onChange={(e) => setPolicyForm({ ...policyForm, level1_pct: Number(e.target.value) })} />
              </div>
              <div>
                <label className="font-medium block mb-1">Internal Weight %</label>
                <Input type="number" disabled={!isAdmin} value={policyForm.internal_weight_pct} onChange={(e) => setPolicyForm({ ...policyForm, internal_weight_pct: Number(e.target.value) })} />
              </div>
              <div>
                <label className="font-medium block mb-1">External Weight %</label>
                <Input type="number" disabled={!isAdmin} value={policyForm.external_weight_pct} onChange={(e) => setPolicyForm({ ...policyForm, external_weight_pct: Number(e.target.value) })} />
              </div>
              <div>
                <label className="font-medium block mb-1">Direct Weight %</label>
                <Input type="number" disabled={!isAdmin} value={policyForm.direct_weight_pct} onChange={(e) => setPolicyForm({ ...policyForm, direct_weight_pct: Number(e.target.value) })} />
              </div>
              <div>
                <label className="font-medium block mb-1">Indirect Weight %</label>
                <Input type="number" disabled={!isAdmin} value={policyForm.indirect_weight_pct} onChange={(e) => setPolicyForm({ ...policyForm, indirect_weight_pct: Number(e.target.value) })} />
              </div>
              {isAdmin && (
                <div className="col-span-full pt-2">
                  <Button type="submit" size="sm"><ShieldCheck className="w-3.5 h-3.5" /> Update Institutional Policy</Button>
                </div>
              )}
            </form>
          </CardBody>
        </Card>
      )}

      {/* Admin User Management */}
      {isAdmin && (
        <Card>
          <CardHeader>
            <h3 className="text-sm font-semibold">Faculty, HOD & Administrator Accounts</h3>
            <Button size="sm" onClick={() => setUserModal(true)}><UserPlus className="w-4 h-4" /> Create Account</Button>
          </CardHeader>
          <CardBody className="p-0 overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 dark:bg-slate-800">
                <tr>
                  <th className="p-3 text-left">Name</th>
                  <th className="p-3 text-left">Email</th>
                  <th className="p-3 text-center">Role</th>
                  <th className="p-3 text-center">Department</th>
                  <th className="p-3 text-center">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {(usersList || []).map((u: any) => (
                  <tr key={u.id}>
                    <td className="p-3 font-medium">{u.profile?.full_name}</td>
                    <td className="p-3">{u.email}</td>
                    <td className="p-3 text-center uppercase"><Badge variant="indigo">{u.role}</Badge></td>
                    <td className="p-3 text-center">{u.profile?.department_name || "—"}</td>
                    <td className="p-3 text-center"><Badge variant={u.is_active ? "success" : "danger"}>{u.is_active ? "Active" : "Disabled"}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardBody>
        </Card>
      )}

      <Modal open={userModal} onClose={() => setUserModal(false)} title="Create Staff Account">
        <form onSubmit={handleCreateUser} className="space-y-3 text-xs">
          <Input required placeholder="Full Name" value={newUser.full_name} onChange={(e) => setNewUser({ ...newUser, full_name: e.target.value })} />
          <Input required type="email" placeholder="Institutional Email" value={newUser.email} onChange={(e) => setNewUser({ ...newUser, email: e.target.value })} />
          <Input required type="password" minLength={8} placeholder="Password (min 8 chars)" value={newUser.password} onChange={(e) => setNewUser({ ...newUser, password: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Select value={newUser.role} onChange={(e) => setNewUser({ ...newUser, role: e.target.value })}>
              <option value="faculty">Faculty</option>
              <option value="hod">HOD</option>
              <option value="admin">Admin</option>
            </Select>
            <Select value={newUser.department_id} onChange={(e) => setNewUser({ ...newUser, department_id: Number(e.target.value) })}>
              {(depts || []).map((d: any) => <option key={d.id} value={d.id}>{d.code}</option>)}
            </Select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setUserModal(false)}>Cancel</Button>
            <Button type="submit">Create Account</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
