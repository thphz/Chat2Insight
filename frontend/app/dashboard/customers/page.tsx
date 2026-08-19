"use client";

import { useCallback, useEffect, useState } from "react";
import { api, formatDate } from "@/lib/api";
import { Card, ErrorNote, PageHeader, Spinner } from "@/components/ui";

export default function CustomersPage() {
  const [customers, setCustomers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setCustomers(await api.customers({ q: search, limit: 200 }));
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Lỗi tải dữ liệu");
    } finally {
      setLoading(false);
    }
  }, [search]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <>
      <PageHeader title="Khách hàng" description="Danh sách khách đã tương tác với fanpage" />

      <form
        onSubmit={(e) => {
          e.preventDefault();
          setSearch(q);
        }}
        className="mb-4 flex"
      >
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Tìm theo tên..."
          className="rounded-l-lg border border-neutral-300 px-3 py-2 text-sm outline-none focus:border-emerald-500"
        />
        <button type="submit" className="rounded-r-lg bg-neutral-800 px-3 text-sm text-white hover:bg-neutral-700">
          Tìm
        </button>
      </form>

      {loading ? (
        <Spinner />
      ) : error ? (
        <ErrorNote message={error} />
      ) : (
        <Card>
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-neutral-200 text-xs uppercase tracking-wide text-neutral-500">
                <th className="pb-2 pr-4 font-medium">Tên</th>
                <th className="pb-2 pr-4 font-medium">Lần đầu</th>
                <th className="pb-2 pr-4 font-medium">Lần cuối</th>
                <th className="pb-2 pr-4 font-medium">Hội thoại</th>
                <th className="pb-2 pr-4 font-medium">Tin nhắn</th>
                <th className="pb-2 pr-4 font-medium">Đã mua</th>
              </tr>
            </thead>
            <tbody>
              {customers.map((c) => (
                <tr key={c.id} className="border-b border-neutral-100 last:border-0">
                  <td className="py-2.5 pr-4 font-medium text-neutral-800">{c.name || "Ẩn danh"}</td>
                  <td className="py-2.5 pr-4 text-neutral-500">{formatDate(c.first_seen_at)}</td>
                  <td className="py-2.5 pr-4 text-neutral-500">{formatDate(c.last_seen_at)}</td>
                  <td className="py-2.5 pr-4 text-neutral-600">{c.total_conversations}</td>
                  <td className="py-2.5 pr-4 text-neutral-600">{c.total_messages}</td>
                  <td className="py-2.5 text-neutral-600">{c.purchase_count}</td>
                </tr>
              ))}
              {customers.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-neutral-400">
                    Không có khách hàng phù hợp.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </Card>
      )}
    </>
  );
}