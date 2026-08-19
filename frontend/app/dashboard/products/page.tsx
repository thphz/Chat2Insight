"use client";

import { useEffect, useState } from "react";
import { api, formatCurrency } from "@/lib/api";
import { Badge, Card, ErrorNote, PageHeader, Spinner } from "@/components/ui";

export default function ProductsPage() {
  const [products, setProducts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      try {
        setProducts(await api.products());
      } catch (e) {
        setError(e instanceof Error ? e.message : "Lỗi tải dữ liệu");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) return <Spinner />;
  if (error) return <ErrorNote message={error} />;

  return (
    <>
      <PageHeader title="Sản phẩm" description="Danh mục gà giống & combo đang bán" />
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
        {products.map((p) => (
          <Card key={p.id}>
            <div className="flex items-start justify-between">
              <h3 className="font-semibold text-neutral-900">{p.name}</h3>
              <Badge color={p.is_active ? "green" : "gray"}>{p.is_active ? "Đang bán" : "Tạm ẩn"}</Badge>
            </div>
            {p.category && (
              <p className="mt-1 text-xs uppercase tracking-wide text-neutral-400">{p.category}</p>
            )}
            <p className="mt-2 text-sm text-neutral-600">{p.description || "Chưa có mô tả."}</p>
            <div className="mt-3 flex items-center justify-between text-sm">
              <span className="text-neutral-500">{p.unit ?? "—"}</span>
              <span className="font-bold text-emerald-700">{formatCurrency(p.price)}</span>
            </div>
          </Card>
        ))}
      </div>
    </>
  );
}