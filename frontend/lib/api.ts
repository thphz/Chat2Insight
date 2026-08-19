// API client cho dashboard — gọi backend FastAPI (localhost:8000) với JWT token.

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem("c2i_token");
}

export function setToken(token: string) {
  window.localStorage.setItem("c2i_token", token);
}

export function clearToken() {
  window.localStorage.removeItem("c2i_token");
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`${API_URL}${path}`, { ...options, headers });
  if (res.status === 401) {
    clearToken();
    if (typeof window !== "undefined") window.location.href = "/login";
    throw new ApiError("Phiên đăng nhập hết hạn", 401);
  }
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new ApiError(body || `HTTP ${res.status}`, res.status);
  }
  return (await res.json()) as T;
}

export const api = {
  login: (username: string, password: string) =>
    fetch(`${API_URL}/api/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ username, password }),
    }).then(async (res) => {
      if (!res.ok) throw new ApiError("Sai tên đăng nhập hoặc mật khẩu", res.status);
      return (await res.json()) as { access_token: string };
    }),

  counts: () => request<{ [k: string]: number }>("/api/analytics/counts"),
  conversationStatus: () => request<{ [k: string]: number }>("/api/analytics/conversation-status"),

  insightsSummary: () => request<any>("/api/insights/summary"),
  funnel: () => request<{ stages: any[] }>("/api/insights/funnel"),
  dropoff: () => request<{ steps: any[] }>("/api/insights/dropoff"),
  objections: () => request<{ objections: any[] }>("/api/insights/objections"),
  lostCustomers: (limit = 10) =>
    request<{ reasons: any[] }>(`/api/insights/lost-customers?limit=${limit}`),

  conversations: (params: Record<string, string | number | undefined> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    return request<any[]>(`/api/conversations?${qs.toString()}`);
  },
  conversation: (id: number) => request<any>(`/api/conversations/${id}`),

  customers: (params: Record<string, string | number | undefined> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    return request<any[]>(`/api/customers?${qs.toString()}`);
  },

  products: () => request<any[]>("/api/products"),
};

export const formatCurrency = (v: number | null | undefined) =>
  v == null ? "—" : `${new Intl.NumberFormat("vi-VN").format(v)}₫`;

export const formatDate = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleString("vi-VN", { dateStyle: "medium", timeStyle: "short" }) : "—";

export const INTENT_LABELS: Record<string, string> = {
  PRICE_INQUIRY: "Hỏi giá",
  PRODUCT_INQUIRY: "Hỏi sản phẩm",
  QUANTITY_INQUIRY: "Hỏi số lượng",
  DELIVERY_INQUIRY: "Hỏi giao hàng",
  AVAILABILITY: "Hỏi còn hàng",
  PURCHASE_INTENT: "Ý định mua",
  SUPPORT: "Cần hỗ trợ",
  COMPLAINT: "Phàn nàn",
  FOLLOW_UP: "Theo dõi",
  OTHER: "Khác",
};

export const OBJECTION_LABELS: Record<string, string> = {
  PRICE: "Giá cả",
  QUALITY: "Chất lượng",
  DELIVERY: "Giao hàng",
  TRUST: "Tin cậy",
  QUANTITY: "Số lượng",
  LOCATION: "Khu vực",
  TIMING: "Thời điểm",
  NO_NEED: "Không có nhu cầu",
  COMPETITOR: "So sánh đối thủ",
  DECISION_MAKER: "Người quyết định",
  OTHER: "Khác",
};

export const FUNNEL_LABELS: Record<string, string> = {
  AWARENESS: "Nhận biết",
  CONSIDERATION: "Cân nhắc",
  DECISION: "Quyết định",
  CONVERSION: "Chốt đơn",
  LOST: "Mất khách",
};

export const CONVERSION_LABELS: Record<string, string> = {
  NO_ACTION: "Chưa xử lý",
  WON: "Thành công",
  LOST: "Mất",
  IN_PROGRESS: "Đang theo",
};