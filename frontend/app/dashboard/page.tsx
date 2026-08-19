"use client";

import { useEffect, useState } from "react";
import { api, formatCurrency, FUNNEL_LABELS, OBJECTION_LABELS } from "@/lib/api";
import { Badge, Card, ErrorNote, PageHeader, Spinner, StatCard } from "@/components/ui";

export default function OverviewPage() {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        const [counts, summary, funnel, objections] = await Promise.all([
          api.counts(),
          api.insightsSummary(),
          api.funnel(),
          api.objections(),
        ]);
        setData({ counts, summary, funnel: funnel.stages, objections: objections.objections });
      } catch (e) {
        setError(e instanceof Error ? e.message : "Lỗi tải dữ liệu");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) return <Spinner />;
  if (error) return <ErrorNote message={error} />;
  if (!data) return null;

  const { counts, summary, funnel, objections } = data;
  const maxStage = Math.max(...funnel.map((s: any) => s.count), 1);
  const topObjection = objections[0];

  return (
    <>
      <PageHeader
        title="Tổng quan"
        description="Chat2Insight — phân tích hội thoại bán hàng trên Messenger"
      />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Hội thoại" value={counts.conversations ?? 0} hint={`${counts.messages ?? 0} tin nhắn`} />
        <StatCard label="Khách hàng" value={counts.customers ?? 0} hint="đã tương tác" />
        <StatCard label="Chốt đơn" value={summary.conversion_count ?? 0} hint={`tỷ lệ ${summary.conversion_rate ?? 0}%`} accent="text-emerald-600" />
        <StatCard label="Cần follow-up" value={summary.followup_needed ?? 0} hint={`${summary.lost_count ?? 0} hội thoại mất khách`} accent="text-amber-600" />
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card
          title="Kênh bán hàng (Funnel)"
          subtitle="Khách dừng lại ở bước nào?"
          action={
            topObjection && (
              <Badge color="red">{OBJECTION_LABELS[topObjection.objection] ?? topObjection.objection}</Badge>
            )
          }
        >
          <div className="space-y-3">
            {funnel.map((s: any) => (
              <div key={s.stage}>
                <div className="mb-1 flex items-center justify-between text-xs">
                  <span className="font-medium text-neutral-700">{FUNNEL_LABELS[s.stage] ?? s.stage}</span>
                  <span className="text-neutral-500">
                    {s.count} · {s.percentage}%
                  </span>
                </div>
                <div className="h-3 overflow-hidden rounded-full bg-neutral-100">
                  <div
                    className={`h-full rounded-full ${s.stage === "CONVERSION" ? "bg-emerald-500" : s.stage === "LOST" ? "bg-red-400" : "bg-sky-400"}`}
                    style={{ width: `${(s.count / maxStage) * 100}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card
          title="Lý do khách không mua"
          subtitle="Phân bố objection trên các hội thoại"
        >
          {objections.length === 0 ? (
            <p className="text-sm text-neutral-500">Chưa có dữ liệu objection.</p>
          ) : (
            <div className="space-y-3">
              {objections.slice(0, 5).map((o: any) => (
                <div key={o.objection}>
                  <div className="mb-1 flex items-center justify-between text-xs">
                    <span className="font-medium text-neutral-700">
                      {OBJECTION_LABELS[o.objection] ?? o.objection}
                    </span>
                    <span className="text-neutral-500">{o.count} · {o.percentage}%</span>
                  </div>
                  <div className="h-2.5 overflow-hidden rounded-full bg-neutral-100">
                    <div className="h-full rounded-full bg-red-400" style={{ width: `${o.percentage}%` }} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card
          title="Trạng thái chuyển đổi"
          subtitle="conversion_status của các hội thoại"
        >
          <div className="space-y-2 text-sm">
            <div className="flex justify-between">
              <span className="text-neutral-600">Tỷ lệ chốt đơn</span>
              <span className="font-semibold text-emerald-600">{summary.conversion_rate}%</span>
            </div>
            <div className="flex justify-between">
              <span className="text-neutral-600">Tỷ lệ mất khách</span>
              <span className="font-semibold text-red-600">{summary.lost_rate}%</span>
            </div>
            <div className="flex justify-between">
              <span className="text-neutral-600">Hội thoại chưa phân tích</span>
              <span className="font-semibold">{summary.total_conversations - summary.analyzed}</span>
            </div>
            {topObjection && (
              <div className="mt-4 rounded-lg border border-neutral-100 bg-neutral-50 p-3 text-xs text-neutral-600">
                ⚠️ Rào cản số 1:{" "}
                <span className="font-semibold text-neutral-800">
                  {OBJECTION_LABELS[topObjection.objection] ?? topObjection.objection}
                </span>{" "}
                — chiếm {topObjection.percentage}% tổng số lý do khách dừng lại.
              </div>
            )}
          </div>
        </Card>
      </div>
    </>
  );
}