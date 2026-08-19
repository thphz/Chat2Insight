"use client";

import { useCallback, useEffect, useState } from "react";
import { api, CONVERSION_LABELS, formatDate, FUNNEL_LABELS, INTENT_LABELS, OBJECTION_LABELS } from "@/lib/api";
import { Badge, Card, ErrorNote, PageHeader, Spinner } from "@/components/ui";

const CONVERSION_FILTERS = ["", "WON", "LOST", "NO_ACTION", "IN_PROGRESS"];

export default function ConversationsPage() {
  const [convs, setConvs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [convStatus, setConvStatus] = useState("");
  const [selected, setSelected] = useState<any>(null);
  const [detail, setDetail] = useState<any>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const list = await api.conversations({
        q: search,
        conversion_status: convStatus,
        limit: 100,
      });
      setConvs(list);
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Lỗi tải dữ liệu");
    } finally {
      setLoading(false);
    }
  }, [search, convStatus]);

  useEffect(() => {
    load();
  }, [load]);

  async function openDetail(conv: any) {
    setSelected(conv);
    setDetail(null);
    try {
      setDetail(await api.conversation(conv.id));
    } catch {
      setDetail(null);
    }
  }

  return (
    <>
      <PageHeader title="Hội thoại" description="Danh sách cuộc trò chuyện với khách hàng — bấm vào để xem chi tiết + phân tích AI" />

      <div className="mb-4 flex flex-wrap gap-2">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            setSearch(q);
          }}
          className="flex"
        >
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Tìm theo tên khách..."
            className="rounded-l-lg border border-neutral-300 px-3 py-2 text-sm outline-none focus:border-emerald-500"
          />
          <button type="submit" className="rounded-r-lg bg-neutral-800 px-3 text-sm text-white hover:bg-neutral-700">
            Tìm
          </button>
        </form>
        <select
          value={convStatus}
          onChange={(e) => setConvStatus(e.target.value)}
          className="rounded-lg border border-neutral-300 px-3 py-2 text-sm outline-none focus:border-emerald-500"
        >
          {CONVERSION_FILTERS.map((s) => (
            <option key={s} value={s}>
              {s === "" ? "Tất cả trạng thái" : CONVERSION_LABELS[s]}
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <Spinner />
      ) : error ? (
        <ErrorNote message={error} />
      ) : (
        <Card>
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-neutral-200 text-xs uppercase tracking-wide text-neutral-500">
                <th className="pb-2 pr-4 font-medium">Khách hàng</th>
                <th className="pb-2 pr-4 font-medium">Bắt đầu</th>
                <th className="pb-2 pr-4 font-medium">Tin nhắn</th>
                <th className="pb-2 pr-4 font-medium">Funnel</th>
                <th className="pb-2 pr-4 font-medium">Lead</th>
                <th className="pb-2 pr-4 font-medium">Trạng thái</th>
              </tr>
            </thead>
            <tbody>
              {convs.map((c) => (
                <tr
                  key={c.id}
                  onClick={() => openDetail(c)}
                  className="cursor-pointer border-b border-neutral-100 last:border-0 hover:bg-neutral-50"
                >
                  <td className="py-2.5 pr-4 font-medium text-neutral-800">
                    {c.customer_name ?? c.platform_conversation_id}
                  </td>
                  <td className="py-2.5 pr-4 text-neutral-500">{formatDate(c.started_at)}</td>
                  <td className="py-2.5 pr-4 text-neutral-600">
                    {c.message_count} ({c.customer_message_count} khách)
                  </td>
                  <td className="py-2.5 pr-4">
                    {c.funnel_stage ? (
                      <Badge color={c.funnel_stage === "CONVERSION" ? "green" : c.funnel_stage === "LOST" ? "red" : "blue"}>
                        {FUNNEL_LABELS[c.funnel_stage] ?? c.funnel_stage}
                      </Badge>
                    ) : (
                      <Badge>—</Badge>
                    )}
                  </td>
                  <td className="py-2.5 pr-4">
                    {c.lead_score != null ? (
                      <div className="flex items-center gap-2">
                        <div className="h-1.5 w-14 overflow-hidden rounded-full bg-neutral-100">
                          <div
                            className="h-full rounded-full bg-emerald-500"
                            style={{ width: `${c.lead_score}%` }}
                          />
                        </div>
                        <span className="text-xs text-neutral-600">{c.lead_score}</span>
                      </div>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="py-2.5">
                    <Badge
                      color={
                        c.conversion_status === "WON"
                          ? "green"
                          : c.conversion_status === "LOST"
                            ? "red"
                            : c.conversion_status === "IN_PROGRESS"
                              ? "amber"
                              : "gray"
                      }
                    >
                      {CONVERSION_LABELS[c.conversion_status] ?? c.conversion_status}
                    </Badge>
                  </td>
                </tr>
              ))}
              {convs.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-neutral-400">
                    Không có hội thoại phù hợp.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </Card>
      )}

      {selected && (
        <div
          className="fixed inset-0 z-30 flex justify-end bg-black/40"
          onClick={() => setSelected(null)}
        >
          <div
            className="flex h-full w-full max-w-2xl flex-col overflow-hidden bg-white shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-neutral-200 px-5 py-3">
              <div>
                <h3 className="font-semibold text-neutral-900">
                  {selected.customer_name ?? detail?.customer?.name ?? "Khách"}
                </h3>
                <p className="text-xs text-neutral-500">{formatDate(selected.started_at)}</p>
              </div>
              <button
                onClick={() => setSelected(null)}
                className="rounded-lg px-2 py-1 text-neutral-500 hover:bg-neutral-100"
              >
                ✕
              </button>
            </div>

            {detail?.analysis && (
              <div className="border-b border-neutral-200 bg-neutral-50 px-5 py-3">
                <div className="mb-1 flex flex-wrap gap-2">
                  {detail.analysis.objection && (
                    <Badge color="red">
                      Objection: {OBJECTION_LABELS[detail.analysis.objection] ?? detail.analysis.objection}
                    </Badge>
                  )}
                  {detail.analysis.funnel_stage && (
                    <Badge color="blue">
                      Funnel: {FUNNEL_LABELS[detail.analysis.funnel_stage] ?? detail.analysis.funnel_stage}
                    </Badge>
                  )}
                  {detail.analysis.followup_needed && <Badge color="amber">Cần follow-up</Badge>}
                </div>
                {detail.analysis.summary && (
                  <p className="text-sm text-neutral-700">💡 {detail.analysis.summary}</p>
                )}
                {detail.analysis.followup_reason && (
                  <p className="mt-1 text-xs text-neutral-500">→ {detail.analysis.followup_reason}</p>
                )}
              </div>
            )}

            <div className="flex-1 space-y-3 overflow-y-auto px-5 py-4">
              {detail?.messages?.map((m: any) => (
                <div
                  key={m.id}
                  className={`flex ${m.sender_type === "customer" ? "justify-start" : "justify-end"}`}
                >
                  <div
                    className={`max-w-[85%] rounded-2xl px-3.5 py-2 text-sm ${
                      m.sender_type === "customer"
                        ? "bg-neutral-100 text-neutral-800"
                        : "bg-emerald-600 text-white"
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{m.content || `[${m.message_type}]`}</p>
                    {m.analysis?.intent && (
                      <p className="mt-1 text-[10px] opacity-70">
                        {INTENT_LABELS[m.analysis.intent] ?? m.analysis.intent}
                        {m.analysis.sentiment ? ` · ${m.analysis.sentiment}` : ""}
                      </p>
                    )}
                  </div>
                </div>
              ))}
              {detail && detail.messages.length === 0 && (
                <p className="py-10 text-center text-sm text-neutral-400">Không có tin nhắn.</p>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}