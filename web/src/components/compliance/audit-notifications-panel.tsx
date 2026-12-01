"use client";

import { Bell, Check, History } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ComplianceAuditLogRecord, NotificationRecordItem } from "@/types";

interface AuditNotificationsPanelProps {
  auditLogs: ComplianceAuditLogRecord[];
  notifications: NotificationRecordItem[];
  onAcknowledgeNotification: (id: string) => Promise<void>;
  onGenerateReminders?: () => Promise<void>;
  generatingReminders?: boolean;
}

export function AuditNotificationsPanel({
  auditLogs,
  notifications,
  onAcknowledgeNotification,
  onGenerateReminders,
  generatingReminders,
}: AuditNotificationsPanelProps) {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base flex items-center gap-2">
            <History className="h-4 w-4 text-emerald-600" />
            Status Audit Log ({auditLogs.length})
          </CardTitle>
          <CardDescription className="text-xs">
            Immutable record of every creation and status transition.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-2 max-h-72 overflow-y-auto">
          {auditLogs.length === 0 ? (
            <p className="text-xs text-muted-foreground">No audit events recorded yet.</p>
          ) : (
            auditLogs.slice(0, 20).map((entry) => (
              <div key={entry.id} className="rounded-md border p-2.5 text-xs space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">{entry.action}</span>
                  <span className="text-[11px] text-muted-foreground">
                    {new Date(entry.created_at).toLocaleString()}
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                  {entry.from_status && (
                    <Badge variant="outline" className="text-[10px]">
                      {entry.from_status}
                    </Badge>
                  )}
                  {entry.from_status && entry.to_status && <span>→</span>}
                  {entry.to_status && (
                    <Badge variant="secondary" className="text-[10px]">
                      {entry.to_status}
                    </Badge>
                  )}
                  {entry.actor_email && (
                    <span className="text-muted-foreground">by {entry.actor_email}</span>
                  )}
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-3 flex flex-row items-start justify-between gap-2">
          <div>
            <CardTitle className="text-base flex items-center gap-2">
              <Bell className="h-4 w-4 text-amber-600" />
              Database Notifications &amp; Reminders ({notifications.length})
            </CardTitle>
            <CardDescription className="text-xs">
              Stored in database for internal tracking (no external emails sent).
            </CardDescription>
          </div>
          {onGenerateReminders && (
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={generatingReminders}
              onClick={() => void onGenerateReminders()}
              className="text-xs shrink-0"
            >
              {generatingReminders ? "Checking..." : "Check Due Reminders"}
            </Button>
          )}
        </CardHeader>
        <CardContent className="space-y-2 max-h-72 overflow-y-auto">
          {notifications.length === 0 ? (
            <p className="text-xs text-muted-foreground">
              No notification records queued yet.
            </p>
          ) : (
            notifications.slice(0, 20).map((notif) => (
              <div key={notif.id} className="rounded-md border p-2.5 text-xs space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">{notif.subject}</span>
                  <Badge
                    variant="outline"
                    className={
                      notif.status === "QUEUED"
                        ? "bg-amber-50 text-amber-800 border-amber-300 text-[10px]"
                        : "bg-emerald-50 text-emerald-800 border-emerald-300 text-[10px]"
                    }
                  >
                    {notif.status}
                  </Badge>
                </div>
                <p className="text-[11px] text-muted-foreground">{notif.message}</p>
                <div className="flex items-center justify-between text-[11px] text-muted-foreground pt-0.5">
                  <span>
                    {notif.channel} • {notif.recipient_role}
                    {notif.recipient_masked ? ` (${notif.recipient_masked})` : ""}
                  </span>
                  {notif.status === "QUEUED" && (
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      onClick={() => void onAcknowledgeNotification(notif.id)}
                      className="h-6 px-2 text-[11px] gap-1"
                    >
                      <Check className="h-3 w-3" />
                      Acknowledge
                    </Button>
                  )}
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
