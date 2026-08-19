"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { clearToken, getToken } from "@/lib/api";

const NAV = [
  { href: "/dashboard", label: "Tổng quan", icon: "◈" },
  { href: "/dashboard/conversations", label: "Hội thoại", icon: "💬" },
  { href: "/dashboard/customers", label: "Khách hàng", icon: "👥" },
  { href: "/dashboard/funnel", label: "Funnel & Mất khách", icon: "🔻" },
  { href: "/dashboard/insights", label: "AI Insights", icon: "✦" },
  { href: "/dashboard/products", label: "Sản phẩm", icon: "🐔" },
];

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [authed, setAuthed] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    setAuthed(true);
  }, [router]);

  if (!authed) return null;

  return (
    <div className="flex min-h-screen bg-neutral-50">
      <aside className="fixed inset-y-0 left-0 z-20 flex w-56 flex-col border-r border-neutral-200 bg-white">
        <div className="border-b border-neutral-200 px-5 py-4">
          <Link href="/dashboard" className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-600 text-sm font-bold text-white">
              C2I
            </span>
            <span className="text-sm font-bold text-neutral-900">Chat2Insight</span>
          </Link>
          <p className="mt-0.5 text-[11px] text-neutral-400">Ecolar — Nhật Ký Chăm Gà</p>
        </div>
        <nav className="flex-1 space-y-0.5 p-3">
          {NAV.map((item) => {
            const active =
              item.href === "/dashboard"
                ? pathname === "/dashboard"
                : pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-2 rounded-lg px-3 py-2 text-sm ${
                  active
                    ? "bg-emerald-50 font-semibold text-emerald-700"
                    : "text-neutral-600 hover:bg-neutral-100"
                }`}
              >
                <span className="w-4 text-center text-sm">{item.icon}</span>
                {item.label}
              </Link>
            );
          })}
        </nav>
        <div className="border-t border-neutral-200 p-3">
          <button
            onClick={() => {
              clearToken();
              router.replace("/login");
            }}
            className="w-full rounded-lg px-3 py-2 text-left text-sm text-neutral-500 hover:bg-neutral-100"
          >
            ⏻ Đăng xuất
          </button>
        </div>
      </aside>
      <main className="ml-56 flex-1 px-8 py-6">{children}</main>
    </div>
  );
}