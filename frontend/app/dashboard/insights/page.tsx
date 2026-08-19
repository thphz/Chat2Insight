"use client";

import { useEffect, useState } from "react";
import {
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import { api, OBJECTION_LABELS } from "@/lib/api";
import { Badge, Card, ErrorNote, PageHeader, Spinner } from "@/components/ui";

const PIE_COLORS = ["#f87171", "#fbbf24", "#60a5fa", "#a78bfa", "#34d399", "#f472b6", "#94a3b8"];

export default function InsightsPage() {
  const [summary, setSummary] = useState<any>(null);
  const [objections, setObjections] = useState<any[]>([]);
  const [lost, setLost] = useState<any[]>([]);
  const [followups, setFollowups] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      try {
        const [s, o, l] = await Promise.all([
          api.insightsSummary(),
          api.objections(),
          api.lostCustomers(8),
        ]);
        setSummary(s);
        setObjections(o.objections);
        setLost(l.reasons);
        // Follow-up: các hội thoại cần chủ động liên hệ (lấy LOST có followup, dùng lost reasons)
        setFollowups(l.reasons.filter((r: any) => r.count > 1));
      } catch (e) {
        setError(e instanceof Error ? e.message : "Lỗi tải dữ liệu");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) return <Spinner />;
  if (error) return <ErrorNote message={error} />;

  const pieData = objections.map((o: any) => ({
    name: OBJECTION_LABELS[o.objection] ?? o.objection,
    value: o.count,
  }));

  return (
    <>
      <PageHeader
        title="AI Insights"
        description="Trả lời câu hỏi: vì sao khách hỏi mà không mua? Nhân viên nên làm gì?"
      />

      {summary?.top_objection && (
        <Card
          title="Kết luận chính"
          subtitle="Tự động từ dữ liệu phân tích AI"
        >
          <p className="text-sm leading-relaxed text-neutral-700">
            Rào cản lớn nhất là{" "}
            <span className="font-semibold text-red-700">
              {OBJECTION_LABELS[summary.top_objection.objection] ?? summary.top_objection.objection}
            </span>{" "}
            ({summary.top_objection.percentage}% số lý do khách dừng). Tỷ lệ chốt đơn hiện tại chỉ{" "}
            <span className="font-semibold">{summary.conversion_rate}%</span>, và có{" "}
            <span className="font-semibold">{summary.followup_needed}</span> hội thoại cần nhân viên
            chủ động liên hệ lại. Ưu tiên hành động: (1) rà soát lại giá/ưu đãi — đây là lý do phổ biến
            nhất khiến khách chưa chốt; (2) theo dõi lại các khách đang cân nhắc (98% khách dừng ở
            bước cân nhắc) trước khi họ nguội đi.
          </p>
        </Card>
      )}

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card title="Vì sao khách không mua" subtitle="Phân bố objection (theo số hội thoại)">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={pieData} dataKey="value" nameKey="name" outerRadius={90} label>
                  {pieData.map((_, i) => (
                    <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="Đề xuất hành động (gợi ý)"
          subtitle="Dựa trên phân tích hiện tại — mẫu sẽ được ML tinh chỉnh ở M8"
        >
          <ul className="space-y-3 text-sm text-neutral-700">
            <li className="flex gap-2">
              <Badge color="red">Giá</Badge>
              <span>
                Chuẩn bị kịch bản trả lời giá: nêu rõ lợi ích vượt trội (gà khỏe, tư vấn 1-1, hỗ trợ
                nuôi) kèm ưu đãi nhỏ để chốt khách đang do dự vì giá.
              </span>
            </li>
            <li className="flex gap-2">
              <Badge color="amber">Follow-up</Badge>
              <span>
                Chủ động nhắn lại trong 24h cho {summary?.followup_needed ?? 0} khách đang cân nhắc —
                hỏi đã suy nghĩ đến đâu, giải đáp thắc mắc còn lại.
              </span>
            </li>
            <li className="flex gap-2">
              <Badge color="blue">Kịch bản</Badge>
              <span>
                Khách hỏi giá/product rồi dừng — cần thêm câu "gợi chốt" hoặc hỏi khu vực giao hàng để
                giữ hội thoại đi tiếp.
              </span>
            </li>
          </ul>
        </Card>

        <Card
          title="Top lý do cụ thể"
          subtitle="Nhóm objection theo chi tiết từng hội thoại"
        >
          <div className="space-y-3">
            {lost.map((r: any, i: number) => (
              <div key={i} className="flex items-start justify-between gap-3 rounded-lg border border-neutral-100 p-3">
                <div>
                  <p className="text-sm text-neutral-800">
                    <span className="font-semibold">{OBJECTION_LABELS[r.objection] ?? r.objection}</span>
                    {r.objection_detail ? ` — ${r.objection_detail}` : ""}
                  </p>
                  <p className="mt-0.5 text-xs text-neutral-500">
                    {r.count} hội thoại · ví dụ: {r.example?.customer_name ?? "?"} (lead {r.example?.lead_score ?? "?"})
                  </p>
                </div>
                <span className="text-sm font-bold text-neutral-400">{r.count}</span>
              </div>
            ))}
          </div>
        </Card>

        <Card title="Khách cần theo dõi (follow-up)" subtitle="Hội thoại nhân viên nên chủ động liên hệ">
          <div className="space-y-2 text-sm">
            {followups.map((r: any, i: number) => (
              <div key={i} className="flex justify-between rounded-lg bg-amber-50 px-3 py-2">
                <span className="text-amber-800">
                  {OBJECTION_LABELS[r.objection] ?? r.objection}
                  {r.objection_detail ? ` — ${r.objection_detail}` : ""}
                </span>
                <span className="font-semibold text-amber-700">{r.count} khách</span>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </>
  );
}