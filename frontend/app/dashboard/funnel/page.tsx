"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Bar,
  BarChart,
  Cell,
  Funnel,
  FunnelChart,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, FUNNEL_LABELS, OBJECTION_LABELS } from "@/lib/api";
import { Card, ErrorNote, PageHeader, Spinner } from "@/components/ui";

const FUNNEL_COLORS = ["#38bdf8", "#60a5fa", "#a78bfa", "#34d399", "#f87171"];

export default function FunnelPage() {
  const [funnel, setFunnel] = useState<any[]>([]);
  const [dropoff, setDropoff] = useState<any[]>([]);
  const [objections, setObjections] = useState<any[]>([]);
  const [lost, setLost] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      try {
        const [f, d, o, l] = await Promise.all([
          api.funnel(),
          api.dropoff(),
          api.objections(),
          api.lostCustomers(10),
        ]);
        setFunnel(f.stages);
        setDropoff(d.steps);
        setObjections(o.objections);
        setLost(l.reasons);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Lỗi tải dữ liệu");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) return <Spinner />;
  if (error) return <ErrorNote message={error} />;

  const funnelData = funnel.map((s: any) => ({
    ...s,
    name: FUNNEL_LABELS[s.stage] ?? s.stage,
  }));

  return (
    <>
      <PageHeader
        title="Funnel & Mất khách"
        description="Khách dừng ở bước nào và lý do họ không mua"
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card title="Kênh bán hàng" subtitle="Số hội thoại ở từng giai đoạn">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <FunnelChart>
                <Tooltip
                  formatter={(value, name) => [`${value}`, name]}
                  labelFormatter={(label) => `Giai đoạn: ${label}`}
                />
                <Funnel dataKey="count" data={funnelData} isAnimationActive>
                  {funnelData.map((entry: any, i: number) => (
                    <Cell key={entry.stage} fill={FUNNEL_COLORS[i % FUNNEL_COLORS.length]} stroke="#fff" />
                  ))}
                  <LabelList position="right" fill="#333" stroke="none" dataKey="name" />
                </Funnel>
              </FunnelChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Drop-off giữa các bước" subtitle="Phần trăm khách không đi tiếp">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dropoff} layout="vertical" margin={{ left: 10, right: 24 }}>
                <XAxis type="number" unit="%" hide />
                <YAxis
                  type="category"
                  dataKey="from_stage"
                  width={90}
                  tickFormatter={(v: string) => FUNNEL_LABELS[v] ?? v}
                />
                <Tooltip
                  formatter={(v: any) => [`${v}%`, "Drop-off"]}
                  labelFormatter={(l: any) => `Từ ${FUNNEL_LABELS[l] ?? l}`}
                />
                <Bar dataKey="dropoff_rate" fill="#f87171" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Phân bố lý do (objection)" subtitle="Tỷ lệ % trong tổng số hội thoại có objection">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={objections} layout="vertical" margin={{ left: 10, right: 24 }}>
                <XAxis type="number" unit="%" hide />
                <YAxis
                  type="category"
                  dataKey="objection"
                  width={90}
                  tickFormatter={(v: string) => OBJECTION_LABELS[v] ?? v}
                />
                <Tooltip
                  formatter={(v: any) => [`${v}%`, "Phần trăm"]}
                  labelFormatter={(l: any) => OBJECTION_LABELS[l] ?? l}
                />
                <Bar dataKey="percentage" fill="#fbbf24" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="Top lý do khách không mua"
          subtitle="Nhóm theo objection + chi tiết (dữ liệu hội thoại LOST/DECISION/CONSIDERATION)"
          action={
            <Link href="/dashboard/conversations" className="text-xs font-medium text-emerald-600 hover:underline">
              Xem hội thoại →
            </Link>
          }
        >
          <div className="space-y-3">
            {lost.map((r: any, i: number) => (
              <div key={i} className="flex items-start justify-between gap-3 rounded-lg border border-neutral-100 bg-neutral-50 p-3">
                <div className="min-w-0">
                  <p className="text-sm font-medium text-neutral-800">
                    {OBJECTION_LABELS[r.objection] ?? r.objection}
                    {r.objection_detail ? ` — ${r.objection_detail}` : ""}
                  </p>
                  <p className="mt-0.5 text-xs text-neutral-500">
                    {r.count} hội thoại · ví dụ: {r.example?.customer_name ?? "?"}
                  </p>
                </div>
                <span className="rounded-full bg-red-100 px-2 py-0.5 text-xs font-semibold text-red-700">
                  {r.count}
                </span>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </>
  );
}