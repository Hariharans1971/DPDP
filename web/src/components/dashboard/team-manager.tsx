"use client";

import * as React from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import {
  Users,
  UserPlus,
  ShieldAlert,
  Loader2,
  Trash2,
  CheckCircle2,
  AlertCircle,
  Lock,
  Mail,
  UserCheck,
} from "lucide-react";
import { addTeamMemberSchema, AddTeamMemberInput } from "@/lib/validations/team";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { SanitizedUser } from "@/lib/services/user-service";
import { UserRole } from "@/types/next-auth";

interface TeamManagerProps {
  initialMembers: SanitizedUser[];
  currentUserId: string;
  currentUserRole: UserRole;
  companyName: string;
}

export function TeamManager({
  initialMembers,
  currentUserId,
  currentUserRole,
  companyName,
}: TeamManagerProps) {
  const isPrivileged = currentUserRole === "OWNER" || currentUserRole === "ADMIN";

  const [members, setMembers] = React.useState<SanitizedUser[]>(initialMembers);
  const [showAddModal, setShowAddModal] = React.useState(false);
  const [isSubmitting, setIsSubmitting] = React.useState(false);
  const [actionLoadingId, setActionLoadingId] = React.useState<string | null>(null);
  const [successMessage, setSuccessMessage] = React.useState<string | null>(null);
  const [errorMessage, setErrorMessage] = React.useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors },
    reset,
  } = useForm<AddTeamMemberInput>({
    resolver: zodResolver(addTeamMemberSchema),
    defaultValues: {
      name: "",
      email: "",
      role: "MEMBER",
      tempPassword: "",
    },
  });

  const onAddMember = async (data: AddTeamMemberInput) => {
    setIsSubmitting(true);
    setSuccessMessage(null);
    setErrorMessage(null);

    try {
      const res = await fetch("/api/team", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });

      const json = await res.json();
      if (!res.ok || !json.success) {
        setErrorMessage(json.error?.message || "Failed to add team member.");
      } else {
        setMembers((prev) => [...prev, json.data]);
        setSuccessMessage(`Team member ${data.name} added successfully.`);
        reset();
        setShowAddModal(false);
      }
    } catch {
      setErrorMessage("Network error: Failed to invite team member.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const onRoleChange = async (targetUserId: string, newRole: UserRole) => {
    setActionLoadingId(targetUserId);
    setSuccessMessage(null);
    setErrorMessage(null);

    try {
      const res = await fetch(`/api/team/${targetUserId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ role: newRole }),
      });

      const json = await res.json();
      if (!res.ok || !json.success) {
        setErrorMessage(json.error?.message || "Failed to update role.");
      } else {
        setMembers((prev) =>
          prev.map((m) => (m.id === targetUserId ? { ...m, role: newRole } : m))
        );
        setSuccessMessage("Member role successfully updated.");
      }
    } catch {
      setErrorMessage("Network error: Failed to update role.");
    } finally {
      setActionLoadingId(null);
    }
  };

  const onRemoveMember = async (targetUserId: string, memberName: string) => {
    if (!confirm(`Are you sure you want to remove ${memberName} from this workspace?`)) {
      return;
    }

    setActionLoadingId(targetUserId);
    setSuccessMessage(null);
    setErrorMessage(null);

    try {
      const res = await fetch(`/api/team/${targetUserId}`, {
        method: "DELETE",
      });

      const json = await res.json();
      if (!res.ok || !json.success) {
        setErrorMessage(json.error?.message || "Failed to remove member.");
      } else {
        setMembers((prev) => prev.filter((m) => m.id !== targetUserId));
        setSuccessMessage(`${memberName} removed from workspace.`);
      }
    } catch {
      setErrorMessage("Network error: Failed to remove member.");
    } finally {
      setActionLoadingId(null);
    }
  };

  const getRoleBadgeVariant = (role: UserRole) => {
    switch (role) {
      case "OWNER":
        return "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300 border-emerald-300";
      case "ADMIN":
        return "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300 border-blue-300";
      default:
        return "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300 border-slate-300";
    }
  };

  return (
    <div className="space-y-6">
      {/* Header and Action */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
            Team & Access Control
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            Manage users and role-based access for{" "}
            <span className="font-semibold text-foreground">{companyName}</span>
          </p>
        </div>

        {isPrivileged && (
          <Button
            onClick={() => setShowAddModal(true)}
            className="bg-emerald-600 hover:bg-emerald-700 text-white gap-2 text-xs"
          >
            <UserPlus className="h-4 w-4" />
            Add Team Member
          </Button>
        )}
      </div>

      {/* Role Notice for Members */}
      {!isPrivileged && (
        <Alert className="border-amber-500/50 bg-amber-500/10 text-amber-800 dark:text-amber-200">
          <Lock className="h-4 w-4 text-amber-600" />
          <AlertTitle className="text-sm font-semibold">View-Only Permissions</AlertTitle>
          <AlertDescription className="text-xs">
            As a <strong>MEMBER</strong>, you can view the team roster. Only <strong>OWNER</strong> and{" "}
            <strong>ADMIN</strong> roles can invite new members or change team roles.
          </AlertDescription>
        </Alert>
      )}

      {/* Messages */}
      {successMessage && (
        <Alert className="border-emerald-500/50 bg-emerald-500/10 text-emerald-800 dark:text-emerald-200">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          <AlertDescription className="text-sm">{successMessage}</AlertDescription>
        </Alert>
      )}

      {errorMessage && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription className="text-sm">{errorMessage}</AlertDescription>
        </Alert>
      )}

      {/* Add Member Form Modal / Panel */}
      {showAddModal && isPrivileged && (
        <Card className="border-emerald-600/30 bg-emerald-50/20 dark:bg-emerald-950/20 shadow-md">
          <CardHeader className="pb-3">
            <CardTitle className="text-base font-bold flex items-center gap-2">
              <UserPlus className="h-4 w-4 text-emerald-600" />
              Invite Team Member
            </CardTitle>
            <CardDescription className="text-xs">
              Assign role-based access for DPDP compliance tasks and workspace data.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit(onAddMember)} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label htmlFor="memberName">Full Name</Label>
                  <Input
                    id="memberName"
                    placeholder="Arjun Nair"
                    disabled={isSubmitting}
                    {...register("name")}
                  />
                  {errors.name && (
                    <p className="text-xs text-destructive">{errors.name.message}</p>
                  )}
                </div>

                <div className="space-y-2">
                  <Label htmlFor="memberEmail">Work Email</Label>
                  <Input
                    id="memberEmail"
                    type="email"
                    placeholder="arjun@company.in"
                    disabled={isSubmitting}
                    {...register("email")}
                  />
                  {errors.email && (
                    <p className="text-xs text-destructive">{errors.email.message}</p>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label htmlFor="roleSelect">Assign Role</Label>
                  <select
                    id="roleSelect"
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background file:border-0 file:bg-transparent file:text-sm file:font-medium placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
                    disabled={isSubmitting}
                    {...register("role")}
                  >
                    <option value="MEMBER">MEMBER (View data, update assigned tasks)</option>
                    <option value="ADMIN">ADMIN (Manage team, settings, and scans)</option>
                    {currentUserRole === "OWNER" && (
                      <option value="OWNER">OWNER (Full control & governance)</option>
                    )}
                  </select>
                  {errors.role && (
                    <p className="text-xs text-destructive">{errors.role.message}</p>
                  )}
                </div>

                <div className="space-y-2">
                  <Label htmlFor="tempPassword">Temporary Password</Label>
                  <Input
                    id="tempPassword"
                    type="password"
                    placeholder="Min. 8 characters"
                    disabled={isSubmitting}
                    {...register("tempPassword")}
                  />
                  {errors.tempPassword && (
                    <p className="text-xs text-destructive">
                      {errors.tempPassword.message}
                    </p>
                  )}
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setShowAddModal(false)}
                  disabled={isSubmitting}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  size="sm"
                  className="bg-emerald-600 hover:bg-emerald-700 text-white gap-2"
                  disabled={isSubmitting}
                >
                  {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
                  Confirm & Add
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Team Roster Card */}
      <Card className="border shadow-sm">
        <CardHeader>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Users className="h-5 w-5 text-emerald-600" />
              <CardTitle className="text-lg">Workspace Members</CardTitle>
            </div>
            <Badge variant="outline" className="text-xs font-semibold">
              {members.length} {members.length === 1 ? "Member" : "Members"}
            </Badge>
          </div>
          <CardDescription className="text-xs">
            All users below have authenticated access scoped strictly to your company workspace.
          </CardDescription>
        </CardHeader>

        <CardContent className="p-0">
          {members.length === 0 ? (
            /* Empty State */
            <div className="p-8 text-center space-y-3">
              <Users className="mx-auto h-8 w-8 text-muted-foreground/60" />
              <p className="text-sm font-semibold">No team members found</p>
              <p className="text-xs text-muted-foreground max-w-sm mx-auto">
                Invite your compliance officers, DPOs, and engineers to collaborate on DPDP audit workflows.
              </p>
            </div>
          ) : (
            <div className="divide-y divide-border">
              {members.map((member) => {
                const isCurrentUser = member.id === currentUserId;
                const isItemLoading = actionLoadingId === member.id;

                return (
                  <div
                    key={member.id}
                    className="flex flex-col sm:flex-row sm:items-center justify-between p-4 sm:px-6 gap-3 hover:bg-muted/30 transition-colors"
                  >
                    <div className="flex items-center gap-3">
                      <div className="flex h-10 w-10 items-center justify-center rounded-full bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 font-bold text-xs border border-emerald-200">
                        {member.name
                          .split(" ")
                          .map((n) => n[0])
                          .slice(0, 2)
                          .join("")
                          .toUpperCase()}
                      </div>
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-sm text-foreground">
                            {member.name}
                          </span>
                          {isCurrentUser && (
                            <span className="text-[10px] bg-muted px-1.5 py-0.5 rounded text-muted-foreground">
                              You
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                          <Mail className="h-3 w-3" />
                          <span>{member.email}</span>
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-3 sm:justify-end">
                      <Badge
                        variant="outline"
                        className={`text-xs px-2 py-0.5 uppercase font-semibold ${getRoleBadgeVariant(
                          member.role
                        )}`}
                      >
                        {member.role}
                      </Badge>

                      {/* Role selection dropdown for privileged users */}
                      {isPrivileged && !isCurrentUser ? (
                        <div className="flex items-center gap-2">
                          <select
                            value={member.role}
                            disabled={isItemLoading}
                            onChange={(e) =>
                              onRoleChange(member.id, e.target.value as UserRole)
                            }
                            className="h-8 rounded-md border border-input bg-background px-2 text-xs ring-offset-background focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
                          >
                            <option value="MEMBER">MEMBER</option>
                            <option value="ADMIN">ADMIN</option>
                            {currentUserRole === "OWNER" && (
                              <option value="OWNER">OWNER</option>
                            )}
                          </select>

                          <Button
                            variant="ghost"
                            size="icon"
                            disabled={isItemLoading}
                            onClick={() => onRemoveMember(member.id, member.name)}
                            className="h-8 w-8 text-muted-foreground hover:text-destructive"
                            title="Remove member"
                          >
                            {isItemLoading ? (
                              <Loader2 className="h-4 w-4 animate-spin" />
                            ) : (
                              <Trash2 className="h-4 w-4" />
                            )}
                          </Button>
                        </div>
                      ) : null}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
