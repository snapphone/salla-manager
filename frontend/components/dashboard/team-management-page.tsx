"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { UserPlus, Users, RefreshCw } from "lucide-react";
import { PageHeading } from "@/components/dashboard/page-heading";
import { EmptyState } from "@/components/dashboard/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useAuth } from "@/components/providers/auth-provider";
import { useStores } from "@/hooks/use-stores";

type StaffRecord = { id: string; email: string; full_name: string; is_active: boolean; is_platform_admin: boolean };
type RoleRecord = { id: string; name: string; description: string | null; is_system: boolean };

async function getError(response: Response) {
  try {
    const payload = (await response.json()) as { detail?: string };
    return payload.detail || "Request failed (" + response.status + ")";
  } catch {
    return "Request failed (" + response.status + ")";
  }
}

export function TeamManagementPage() {
  const { apiFetch } = useAuth();
  const { stores, isLoading: storesLoading } = useStores();
  const [storeId, setStoreId] = useState("");
  const [staff, setStaff] = useState<StaffRecord[]>([]);
  const [roles, setRoles] = useState<RoleRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [canManage, setCanManage] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [roleId, setRoleId] = useState("");

  useEffect(() => {
    if (!storeId && stores.length) setStoreId(stores[0].id);
  }, [stores, storeId]);

  const load = useCallback(async () => {
    if (!storeId) return;
    setLoading(true);
    setError("");
    try {
      const [staffResponse, rolesResponse, manageProbe] = await Promise.all([
        apiFetch("/team?store_id=" + encodeURIComponent(storeId), { cache: "no-store" }),
        apiFetch("/team/roles", { cache: "no-store" }),
        apiFetch("/team", { cache: "no-store" }),
      ]);
      setCanManage(manageProbe.ok);
      if (!staffResponse.ok) throw new Error(await getError(staffResponse));
      if (!rolesResponse.ok) throw new Error(await getError(rolesResponse));
      setStaff((await staffResponse.json()) as StaffRecord[]);
      const roleList = (await rolesResponse.json()) as RoleRecord[];
      setRoles(roleList);
      setRoleId((current) => current || roleList[0]?.id || "");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load team");
      setStaff([]);
    } finally {
      setLoading(false);
    }
  }, [apiFetch, storeId]);

  useEffect(() => { void load(); }, [load]);

  async function createStaff(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!storeId || !roleId) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/team", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ full_name: fullName, email, password, is_active: true }),
      });
      if (!response.ok) throw new Error(await getError(response));
      const created = (await response.json()) as StaffRecord;
      const roleResponse = await apiFetch("/team/" + created.id + "/roles", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ role_id: roleId }),
      });
      if (!roleResponse.ok) throw new Error("Staff account created, but role assignment failed: " + await getError(roleResponse));
      const storeResponse = await apiFetch("/team/" + created.id + "/stores", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ store_id: storeId }),
      });
      if (!storeResponse.ok) throw new Error("Staff account and role created, but store assignment failed: " + await getError(storeResponse));
      setFullName("");
      setEmail("");
      setPassword("");
      setNotice("Staff account created and assigned to the selected store.");
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to create staff account");
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <PageHeading eyebrow="Administration" title="Team" description="Create staff accounts and assign roles and store access." action={<Button variant="secondary" onClick={() => void load()} disabled={loading}><RefreshCw className="size-4" /> Refresh</Button>} />
      <div className="mb-5 max-w-sm">
        <label htmlFor="team-store" className="mb-2 block text-xs font-semibold text-slate-600">Store scope</label>
        <Select id="team-store" className="w-full" value={storeId} onChange={(event) => setStoreId(event.target.value)} disabled={storesLoading || !stores.length}>
          {stores.map((store) => <option key={store.id} value={store.id}>{store.name}</option>)}
        </Select>
      </div>
      {error ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div> : null}
      {notice ? <div role="status" className="mb-5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{notice}</div> : null}
      <div className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
        <Card>
          <CardHeader><CardTitle>Staff assigned to this store</CardTitle><p className="text-xs text-slate-500">The server limits this list to the selected store and your permissions.</p></CardHeader>
          <CardContent>
            {loading || storesLoading ? <div className="py-10 text-center text-sm text-slate-400">Loading team…</div> :
              staff.length === 0 ? <EmptyState icon={Users} title="No staff records" description="No staff members are currently assigned to this store, or your account cannot view this team." /> :
              <div className="overflow-x-auto">
                <table className="w-full min-w-[520px] text-left text-sm">
                  <thead><tr className="border-b border-border text-[11px] font-semibold uppercase tracking-wide text-slate-400"><th className="pb-3 pr-4">Staff member</th><th className="pb-3 pr-4">Account</th><th className="pb-3">Status</th></tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {staff.map((member) => <tr key={member.id}>
                      <td className="py-3 pr-4"><p className="font-medium text-slate-800">{member.full_name}</p><p className="mt-0.5 font-mono text-[10px] text-slate-400">{member.id.slice(0, 8)}</p></td>
                      <td className="py-3 pr-4 text-slate-600">{member.email}</td>
                      <td className="py-3"><Badge variant={member.is_active ? "success" : "danger"}>{member.is_active ? "Active" : "Inactive"}</Badge></td>
                    </tr>)}
                  </tbody>
                </table>
              </div>
            }
          </CardContent>
        </Card>
        {canManage ? (
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><UserPlus className="size-4 text-blue-700" /> Add staff member</CardTitle><p className="text-xs text-slate-500">A staff account is separate from Salla customers.</p></CardHeader>
            <CardContent>
              <form onSubmit={createStaff} className="space-y-3">
                <div><label htmlFor="staff-name" className="mb-1.5 block text-xs font-medium text-slate-600">Full name</label><Input id="staff-name" value={fullName} onChange={(event) => setFullName(event.target.value)} required maxLength={150} /></div>
                <div><label htmlFor="staff-email" className="mb-1.5 block text-xs font-medium text-slate-600">Work email</label><Input id="staff-email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required maxLength={320} /></div>
                <div><label htmlFor="staff-password" className="mb-1.5 block text-xs font-medium text-slate-600">Temporary password</label><Input id="staff-password" type="password" value={password} onChange={(event) => setPassword(event.target.value)} required minLength={12} autoComplete="new-password" /><p className="mt-1 text-[11px] text-slate-400">At least 12 characters.</p></div>
                <div><label htmlFor="staff-role" className="mb-1.5 block text-xs font-medium text-slate-600">Role</label><Select id="staff-role" className="w-full" value={roleId} onChange={(event) => setRoleId(event.target.value)} required><option value="">Select role</option>{roles.map((role) => <option key={role.id} value={role.id}>{role.name}</option>)}</Select></div>
                <Button type="submit" className="w-full" disabled={saving || !storeId || !roleId}>{saving ? "Creating…" : "Create and assign staff"}</Button>
              </form>
            </CardContent>
          </Card>
  
        ) : (
          <Card>
            <CardContent className="pt-6">
              <div className="rounded-xl bg-slate-50 p-4">
                <p className="text-sm font-semibold text-slate-800">View-only team access</p>
                <p className="mt-1 text-xs leading-5 text-slate-500">Your role can view staff assigned to this store. A user with team.manage permission must create accounts and change assignments.</p>
              </div>
            </CardContent>
          </Card>
        )}      </div>
    </>
  );
}
