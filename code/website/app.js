/* ============================================================
   Bé Robi — Hệ thống điều khiển & tương tác Robot Tự hành TTTM
   Giao diện hiện đại, phân quyền 3 vai trò, báo lỗi hoàn toàn bằng chữ
   ============================================================ */

(() => {
  "use strict";

  // ----------------------------------------------------------
  // 1. BỘ ICON SVG HIỆN ĐẠI (Không dùng emoji, hoạt động offline)
  // ----------------------------------------------------------
  const ICONS = {
    home: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9.5L12 3l9 6.5V20a1 1 0 0 1-1 1h-5.5v-6.5h-5V21H4a1 1 0 0 1-1-1z"/></svg>`,
    package: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 9.4 7.55 4.24"/><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.29 7 12 12 20.71 7"/><line x1="12" y1="22" x2="12" y2="12"/></svg>`,
    map: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6"/><line x1="8" y1="2" x2="8" y2="18"/><line x1="16" y1="6" x2="16" y2="22"/></svg>`,
    chat: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>`,
    gamepad: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="6" y1="12" x2="10" y2="12"/><line x1="8" y1="10" x2="8" y2="14"/><circle cx="15" cy="13" r="1" fill="currentColor"/><circle cx="18" cy="11" r="1" fill="currentColor"/><rect x="2" y="6" width="20" height="12" rx="4"/></svg>`,
    settings: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>`,
    battery: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="7" width="18" height="10" rx="2"/><line x1="22" y1="11" x2="22" y2="13"/></svg>`,
    pin: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>`,
    shield: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>`,
    lock: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>`,
    unlock: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 9.9-1"/></svg>`,
    send: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>`,
    volume: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>`,
    volumeOff: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/></svg>`,
    users: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>`,
    cpu: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/><line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/><line x1="20" y1="9" x2="23" y2="9"/><line x1="20" y1="14" x2="23" y2="14"/><line x1="1" y1="9" x2="4" y2="9"/><line x1="1" y1="14" x2="4" y2="14"/></svg>`,
    spark: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.9 5.7L19.6 10.6l-5.7 1.9L12 18.2l-1.9-5.7-5.7-1.9 5.7-1.9z"/></svg>`,
    list: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/></svg>`,
    check: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>`,
    alert: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>`,
    info: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>`,
    arrowUp: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>`,
    arrowDown: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><polyline points="19 12 12 19 5 12"/></svg>`,
    arrowLeft: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><line x1="19" y1="12" x2="5" y2="12"/><polyline points="12 19 5 12 12 5"/></svg>`,
    arrowRight: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/></svg>`,
    rotateLeft: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="1 4 1 10 7 10"/><path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"/></svg>`,
    rotateRight: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>`,
    stop: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>`,
    plus: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>`,
    nav: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="3 11 22 2 13 21 11 13 3 11"/></svg>`,
    trash: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/></svg>`,
    camera: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>`,
    backspace: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 4H8l-7 8 7 8h13a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2z"/><line x1="18" y1="9" x2="12" y2="15"/><line x1="12" y1="9" x2="18" y2="15"/></svg>`
  };

  // ----------------------------------------------------------
  // 2. CHUẨN HÓA THÔNG BÁO LỖI BẰNG CHỮ (KHÔNG BAO GIỜ HIỆN MÃ LỖI)
  // ----------------------------------------------------------
  function toFriendlyError(rawMessage, fallback) {
    const defaultMsg = fallback || "Thao tác chưa thể hoàn tất lúc này. Vui lòng thử lại sau ít giây.";
    if (!rawMessage) return defaultMsg;

    const text = String(rawMessage).trim();
    const lower = text.toLowerCase();

    // Lọc bỏ các thông báo kỹ thuật / mã HTTP / lỗi mạng thô
    if (
      lower.includes("failed to fetch") ||
      lower.includes("networkerror") ||
      lower.includes("err_connection") ||
      lower.includes("load failed") ||
      lower.includes("aborterror")
    ) {
      return "Không thể kết nối tới robot. Vui lòng kiểm tra mạng Wi-Fi hoặc đảm bảo máy chủ đang hoạt động.";
    }
    if (lower.includes("unexpected token") || lower.includes("json")) {
      return "Dữ liệu phản hồi từ robot chưa đầy đủ. Vui lòng tải lại trang và thử lại.";
    }
    if (/\b(400|401|403|404|405|408|500|502|503|504)\b/.test(lower) || lower.startsWith("http ")) {
      if (lower.includes("401")) return "Phiên đăng nhập chưa hợp lệ hoặc đã hết hạn. Vui lòng đăng nhập lại.";
      if (lower.includes("403")) return "Bạn chưa có quyền thực hiện chức năng này. Vui lòng đăng nhập bằng tài khoản phù hợp.";
      if (lower.includes("404")) return "Không tìm thấy thông tin bạn yêu cầu trên hệ thống.";
      if (lower.includes("500") || lower.includes("502") || lower.includes("503")) {
        return "Hệ thống robot đang bận xử lý. Vui lòng thử lại sau ít giây.";
      }
      return defaultMsg;
    }

    return text;
  }

  function statusCodeToVietnamese(status) {
    if (status === 400) return "Thông tin nhập vào chưa đầy đủ hoặc chưa đúng định dạng. Vui lòng kiểm tra lại.";
    if (status === 401) return "Tên đăng nhập hoặc mật khẩu chưa chính xác. Vui lòng thử lại.";
    if (status === 403) return "Bạn không có quyền thực hiện thao tác này. Vui lòng đăng nhập bằng tài khoản được cấp quyền.";
    if (status === 404) return "Không tìm thấy dữ liệu phù hợp trên hệ thống.";
    if (status >= 500) return "Hệ thống robot đang gặp gián đoạn tạm thời. Vui lòng thử lại sau ít giây.";
    return "Không thể thực hiện yêu cầu lúc này. Vui lòng thử lại.";
  }

  function showToast(message, type = "info") {
    const stack = document.getElementById("toast-stack");
    if (!stack) return;
    const icon = type === "success" ? ICONS.check : type === "error" || type === "warning" ? ICONS.alert : ICONS.info;
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.innerHTML = `${icon}<span>${escapeHtml(toFriendlyError(message))}</span>`;
    stack.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateY(-6px)";
      el.style.transition = "all 0.2s ease";
      setTimeout(() => el.remove(), 220);
    }, 3800);
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // ----------------------------------------------------------
  // 3. TRẠNG THÁI ỨNG DỤNG & PHÂN QUYỀN
  // ----------------------------------------------------------
  const state = {
    token: localStorage.getItem("robi_token") || "",
    user: null, // { id, username, role, fullName }
    route: "/home",
    connected: true,
    robot: {
      name: "Bé Robi",
      status_text: "Đang sẵn sàng phục vụ",
      direction: "Đứng yên",
      speed: 26,
      battery_percent: 88,
      battery_voltage: 11.85,
      emotion: "happy",
      current_location: "Điểm chính",
      obstacle_status: "An toàn",
      obstacle_cm: 45,
      map_x: 1000,
      map_y: 220,
      heading: 270
    },
    activeMissionsCount: 0,
    missions: [],
    notifications: [],
    unreadNotifs: 0,
    seenNotifIds: new Set(),
    mapGraph: { nodes: {}, edges: [], stores: {} },
    obstacles: [],
    navPath: [],
    previewPath: [],
    actualTrail: [],
    selectedPlaceId: null,
    mapCategory: "all",
    mapSearchQuery: "",
    obstaclePlaceMode: false,
    renderPose: { x: 1000, y: 220, heading: 270 },
    mapCam: { scale: 1, tx: 0, ty: 0, targetScale: 1, targetTx: 0, targetTy: 0, initialized: false },
    mapRafId: null,
    camRafId: null,
    camOverlayEnabled: true,
    pollTimerId: null,
    otpValue: "",
    chatHistory: [
      {
        sender: "bot",
        text: "Xin chào quý khách! Em là Bé Robi — trợ lý tự hành tại TTTM MegaMall. Anh/chị cần tìm gian hàng, xem đường đi hay kiểm tra đơn nhận hàng cứ nhắn cho em nhé."
      }
    ],
    voiceEnabled: false,
    settingsTab: "users",
    usersList: [],
    aiConfig: { provider: "local", model: "gemini-1.5-flash", apiKey: "" },
    pinoutData: null,
    logs: []
  };

  function getRole() {
    return state.user && state.user.role ? state.user.role : "guest";
  }

  function isStaff() {
    const r = getRole();
    return r === "manager" || r === "admin" || r === "staff";
  }

  function isAdmin() {
    return getRole() === "admin";
  }

  const ROLE_LABELS = {
    guest: "Khách hàng",
    manager: "Điều phối viên",
    admin: "Quản trị viên"
  };

  const MISSION_STATUS_VI = {
    GOING_TO_PICKUP: { label: "Đang đến điểm lấy", cls: "badge-blue", step: 1 },
    AT_PICKUP: { label: "Đã đến điểm lấy — Chờ để bưu phẩm", cls: "badge-amber", step: 2 },
    GOING_TO_DROPOFF: { label: "Đang giao đến điểm nhận", cls: "badge-blue", step: 3 },
    AT_DROPOFF: { label: "Đã đến điểm giao — Chờ nhận bưu phẩm", cls: "badge-teal", step: 4 },
    COMPLETED: { label: "Đã hoàn tất", cls: "badge-teal", step: 5 },
    PENDING: { label: "Đang đến điểm lấy", cls: "badge-blue", step: 1 },
    EN_ROUTE: { label: "Đang giao bưu phẩm", cls: "badge-blue", step: 3 },
    ARRIVED: { label: "Đã đến điểm giao", cls: "badge-teal", step: 4 }
  };

  const STORE_OPTIONS = [
    "Điểm chính",
    "Điểm phụ 1",
    "Điểm phụ 2"
  ];

  const ROUTES = [
    { path: "/map", label: "Bản đồ", subtitle: "Sơ đồ tuyến line gồm 1 Điểm chính và 2 Điểm phụ", icon: "map", roles: ["guest", "manager", "admin"], section: "Dịch vụ khách hàng" },
    { path: "/chat", label: "Hỏi đáp", subtitle: "Trò chuyện cùng trợ lý Bé Robi", icon: "chat", roles: ["guest", "manager", "admin"], section: "Dịch vụ khách hàng" },
    { path: "/home", label: "Tổng quan", subtitle: "Theo dõi pin, cảm biến và trạng thái hoạt động của robot", icon: "home", roles: ["manager", "admin"], section: "Vận hành" },
    { path: "/don-hang", label: "Giao hàng", subtitle: "Tạo đơn mới, xác nhận đã giao và theo dõi danh sách đơn hàng", icon: "package", roles: ["manager", "admin"], section: "Vận hành" },
    { path: "/dieu-hanh", label: "Điều hành", subtitle: "Màn hình Camera CSI và bàn lái Mecanum 8 hướng", icon: "gamepad", roles: ["manager", "admin"], section: "Vận hành" },
    { path: "/cai-dat", label: "Hệ thống", subtitle: "Phân quyền nhân viên, cấu hình AI, chân GPIO và nhật ký", icon: "settings", roles: ["admin"], section: "Quản trị" }
  ];

  // ----------------------------------------------------------
  // 4. API CLIENT (Tự gắn Bearer Token + Dịch lỗi bằng chữ)
  // ----------------------------------------------------------
  async function apiRequest(url, options = {}) {
    const headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
    if (state.token) {
      headers["Authorization"] = `Bearer ${state.token}`;
    }
    try {
      const resp = await fetch(url, Object.assign({}, options, { headers }));
      let data = {};
      try {
        data = await resp.json();
      } catch (_) {
        data = {};
      }
      if (!resp.ok) {
        const msg = data.error || data.message || statusCodeToVietnamese(resp.status);
        throw new Error(toFriendlyError(msg, statusCodeToVietnamese(resp.status)));
      }
      return data;
    } catch (err) {
      throw new Error(toFriendlyError(err && err.message ? err.message : ""));
    }
  }

  // ----------------------------------------------------------
  // 5. ĐỒNG BỘ THANH ĐIỀU HƯỚNG & TRẠNG THÁI NGƯỜI DÙNG
  // ----------------------------------------------------------
  function updateAuthUI() {
    const role = getRole();
    const userNameEl = document.getElementById("user-name");
    const userRoleEl = document.getElementById("user-role-tag");
    const avatarEl = document.getElementById("user-avatar");
    const btnLogin = document.getElementById("btn-open-login");
    const btnLogout = document.getElementById("btn-logout");
    const btnTopEstop = document.getElementById("btn-top-estop");
    const mobileAuthLabel = document.getElementById("mobile-auth-label");

    if (state.user) {
      const fullName = state.user.fullName || state.user.username;
      userNameEl.textContent = fullName;
      userRoleEl.textContent = state.user.station ? `Trạm: ${state.user.station}` : (ROLE_LABELS[role] || "Nhân viên");
      const initials = fullName.split(" ").filter(Boolean).slice(-2).map(w => w[0].toUpperCase()).join("") || "NV";
      avatarEl.textContent = initials;
      btnLogin.classList.add("hidden");
      btnLogout.classList.remove("hidden");
      mobileAuthLabel.textContent = "Đăng xuất";
    } else {
      userNameEl.textContent = "Khách tham quan";
      userRoleEl.textContent = ROLE_LABELS.guest;
      avatarEl.textContent = "KH";
      btnLogin.classList.remove("hidden");
      btnLogout.classList.add("hidden");
      mobileAuthLabel.textContent = "Đăng nhập";
    }

    const chipBat = document.getElementById("chip-battery");
    const chipLoc = document.getElementById("chip-location");
    if (isStaff()) {
      btnTopEstop.classList.remove("hidden");
      if (chipBat) chipBat.classList.remove("hidden");
      if (chipLoc) chipLoc.classList.remove("hidden");
    } else {
      btnTopEstop.classList.add("hidden");
      if (chipBat) chipBat.classList.add("hidden");
      if (chipLoc) chipLoc.classList.add("hidden");
    }

    renderNavigation();
  }

  function renderNavigation() {
    const role = getRole();
    const visibleRoutes = ROUTES.filter(r => r.roles.includes(role));
    const sidebarNav = document.getElementById("sidebar-nav");
    const mobileNav = document.getElementById("mobile-nav");

    let lastSection = "";
    let sideHtml = "";
    visibleRoutes.forEach(item => {
      if (item.section !== lastSection) {
        lastSection = item.section;
        sideHtml += `<div class="nav-section-label">${item.section}</div>`;
      }
      const active = state.route === item.path ? "active" : "";
      const badge = item.path === "/don-hang" && state.activeMissionsCount > 0
        ? `<span class="nav-badge">${state.activeMissionsCount}</span>` : "";
      sideHtml += `
        <button type="button" class="nav-item ${active}" data-route="${item.path}">
          ${ICONS[item.icon]}
          <span>${item.label}</span>
          ${badge}
        </button>`;
    });
    sidebarNav.innerHTML = sideHtml;

    mobileNav.innerHTML = visibleRoutes.slice(0, 5).map(item => `
      <button type="button" class="mobile-nav-btn ${state.route === item.path ? "active" : ""}" data-route="${item.path}">
        ${ICONS[item.icon]}
        <span>${item.label}</span>
      </button>
    `).join("");

    document.querySelectorAll("[data-route]").forEach(btn => {
      btn.addEventListener("click", () => navigate(btn.dataset.route));
    });
  }

  function normalizeRoute(pathname) {
    const map = {
      "/": "/home",
      "/trang-chu": "/home",
      "/home": "/home",
      "/nhan-hang": "/don-hang",
      "/don-hang": "/don-hang",
      "/tao-don": "/don-hang",
      "/map": "/map",
      "/ban-do": "/map",
      "/chat": "/chat",
      "/tro-chuyen": "/chat",
      "/dieu-hanh": "/dieu-hanh",
      "/quan-ly": "/dieu-hanh",
      "/cai-dat": "/cai-dat",
      "/he-thong": "/cai-dat"
    };
    return map[pathname] || "/home";
  }

  function navigate(path, push = true) {
    let normalized = normalizeRoute(path);
    // Khách hàng chỉ sử dụng 2 mục: Bản đồ (mặc định) và Hỏi đáp
    if (!isStaff() && (normalized === "/home" || normalized === "/don-hang")) {
      normalized = "/map";
    }
    state.route = normalized;
    if (push && window.location.pathname !== normalized) {
      history.pushState({ route: normalized }, "", normalized);
    }

    const meta = ROUTES.find(r => r.path === normalized) || ROUTES[0];
    document.getElementById("page-title").textContent = meta.label;
    document.getElementById("page-subtitle").textContent = meta.subtitle;

    renderNavigation();
    renderCurrentView();
    restartTelemetryPolling();
  }

  function restartTelemetryPolling() {
    if (state.pollTimerId) clearInterval(state.pollTimerId);
    const intervalMs = (state.route === "/map" || state.route === "/dieu-hanh") ? 300 : (state.route === "/don-hang" ? 600 : 1800);
    state.pollTimerId = setInterval(refreshTelemetry, intervalMs);
  }

  // ----------------------------------------------------------
  // 6. ĐỒNG BỘ DỮ LIỆU THỜI GIAN THỰC (POLLING)
  // ----------------------------------------------------------
  async function refreshTelemetry() {
    try {
      const data = await apiRequest("/api/status", { method: "GET" });
      state.connected = true;
      state.robot = Object.assign({}, state.robot, data.robot || data);
      state.activeMissionsCount = data.active_missions || 0;
      if (Array.isArray(data.obstacles)) state.obstacles = data.obstacles;
      const navSt = String((data.robot && data.robot.nav_state) || data.nav_state || "IDLE").toUpperCase();
      if (navSt === "ARRIVED" || navSt === "IDLE") {
        state.navPath = [];
      } else if (Array.isArray(data.active_path_nodes)) {
        state.navPath = data.active_path_nodes;
      } else if (Array.isArray(data.nav_path)) {
        state.navPath = data.nav_path;
      } else if (data.robot && Array.isArray(data.robot.active_path_nodes)) {
        state.navPath = data.robot.active_path_nodes;
      }
      if (Array.isArray(data.actual_trail)) state.actualTrail = data.actual_trail;
      else if (data.robot && Array.isArray(data.robot.actual_trail)) state.actualTrail = data.robot.actual_trail;

      document.getElementById("conn-dot").className = "status-dot online";
      document.getElementById("conn-text").textContent = "Robot đang kết nối";
      document.getElementById("top-battery").textContent = `${state.robot.battery_percent ?? 88}%`;
      document.getElementById("top-location").textContent = state.robot.current_location || "Tầng 1";

      updateLiveElements();
      if (isStaff()) {
        pollNotifications();
      }
    } catch (_) {
      state.connected = false;
      document.getElementById("conn-dot").className = "status-dot offline";
      document.getElementById("conn-text").textContent = "Mất kết nối tới robot";
    }
  }

  function updateLiveElements() {
    const r = state.robot;
    const setText = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.textContent = val;
    };

    setText("home-battery", `${r.battery_percent ?? 88}%`);
    setText("home-voltage", `${Number(r.battery_voltage ?? 11.85).toFixed(2)} V • Pin 3S2P`);
    setText("home-location", r.current_location || "Sảnh Trung Tâm");
    setText("home-direction", r.direction || "Đứng yên");
    setText("home-obstacle", r.obstacle_status || "An toàn");
    setText("home-obstacle-cm", `Khoảng cách vật cản: ${Number(r.obstacle_cm ?? 45).toFixed(0)} cm`);
    setText("oled-emotion-text", emotionToVietnamese(r.emotion));

    const oledSvg = document.getElementById("oled-face-svg");
    if (oledSvg) oledSvg.innerHTML = renderOledFacePaths(r.emotion);

    // Cập nhật trang Điều hành (2 cảm biến HC-SR04 Trái/Phải + Camera HUD)
    setText("ctrl-direction", r.direction || "Đứng yên");
    setText("ctrl-location", r.current_location || "Điểm chính");
    setText("ctrl-obstacle", `${r.obstacle_status || "An toàn"} (${Number(r.obstacle_cm ?? 45).toFixed(0)} cm)`);
    setText("map-live-speed", `${r.speed ?? 26}%`);
    setText("cam-hud-loc", r.current_location || "Điểm chính");
    setText("cam-hud-dir", `${r.direction || "Đứng yên"} • ${r.speed ?? 26}%`);

    const updateSonarCard = (side, rawVal) => {
      const val = Number(rawVal ?? 45);
      const valEl = document.getElementById(`ops-us-${side}-val`);
      const barEl = document.getElementById(`ops-us-${side}-bar`);
      const stEl = document.getElementById(`ops-us-${side}-status`);
      if (valEl) valEl.textContent = `${val.toFixed(0)} cm`;
      if (barEl) {
        const pct = Math.max(6, Math.min(100, (val / 100) * 100));
        barEl.style.width = `${pct}%`;
        barEl.style.background = val < 18 ? "#e11d48" : val < 30 ? "#f59e0b" : "#10b981";
      }
      if (stEl) {
        stEl.className = `badge ${val < 18 ? "badge-red" : val < 30 ? "badge-amber" : "badge-teal"}`;
        stEl.textContent = val < 18 ? "Rất gần" : val < 30 ? "Cảnh báo" : "Thoáng";
      }
    };
    updateSonarCard("left", r.ultrasonic_left_cm ?? r.obstacle_cm ?? 45);
    updateSonarCard("right", r.ultrasonic_right_cm ?? r.obstacle_cm ?? 45);
    // Tự động đồng bộ tiến trình đơn giao hàng khi đang mở trang Giao hàng
    if (state.route === "/don-hang") {
      loadDeliveryData();
    }
  }

  function emotionToVietnamese(em) {
    const map = {
      happy: "Vui vẻ • Sẵn sàng",
      laughing: "Hân hoan phục vụ",
      waving: "Đang chào quý khách",
      thinking: "Đang suy nghĩ",
      talking: "Đang trò chuyện",
      love: "Rất vui được hỗ trợ"
    };
    return map[em] || "Sẵn sàng phục vụ";
  }

  function renderOledFacePaths(em) {
    if (em === "laughing" || em === "love") {
      return `<path d="M18 22 Q26 12 34 22" stroke="currentColor" stroke-width="4" fill="none" stroke-linecap="round"/>
              <path d="M62 22 Q70 12 78 22" stroke="currentColor" stroke-width="4" fill="none" stroke-linecap="round"/>
              <path d="M34 36 Q48 50 62 36" stroke="currentColor" stroke-width="4" fill="none" stroke-linecap="round"/>`;
    }
    if (em === "thinking") {
      return `<circle cx="28" cy="20" r="6" fill="currentColor"/>
              <circle cx="68" cy="20" r="6" fill="currentColor"/>
              <line x1="38" y1="40" x2="58" y2="38" stroke="currentColor" stroke-width="4" stroke-linecap="round"/>`;
    }
    return `<circle cx="28" cy="20" r="6.5" fill="currentColor"/>
            <circle cx="68" cy="20" r="6.5" fill="currentColor"/>
            <path d="M36 36 Q48 46 60 36" stroke="currentColor" stroke-width="4" fill="none" stroke-linecap="round"/>`;
  }

  // ----------------------------------------------------------
  // 7. RENDER TỪNG MÀN HÌNH
  // ----------------------------------------------------------
  function renderCurrentView() {
    const root = document.getElementById("view-root");
    const route = state.route;

    // Kiểm tra phân quyền trước khi hiển thị
    const routeMeta = ROUTES.find(r => r.path === route);
    if (routeMeta && !routeMeta.roles.includes(getRole())) {
      renderAccessDenied(root, routeMeta);
      return;
    }

    if (route === "/home") renderHome(root);
    else if (route === "/don-hang") renderDeliveryView(root);
    else if (route === "/map") renderMapView(root);
    else if (route === "/chat") renderChatView(root);
    else if (route === "/dieu-hanh") renderOperationsView(root);
    else if (route === "/cai-dat") renderSettingsView(root);

    updateLiveElements();
  }

  function renderAccessDenied(root, routeMeta) {
    const needed = routeMeta.roles.includes("manager") ? "Điều phối viên hoặc Quản trị viên" : "Quản trị viên";
    root.innerHTML = `
      <div class="card access-gate">
        <div class="access-icon">${ICONS.lock}</div>
        <h2 style="margin:0 0 8px;font-family:var(--font-display)">Khu vực giới hạn quyền truy cập</h2>
        <p class="muted-text" style="margin-bottom:22px">
          Trang <strong>${escapeHtml(routeMeta.label)}</strong> chỉ dành cho tài khoản <strong>${needed}</strong>.
          Vui lòng đăng nhập bằng tài khoản phù hợp để tiếp tục.
        </p>
        <div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap">
          <button type="button" class="btn btn-primary" id="gate-login-btn">Đăng nhập ngay</button>
          <button type="button" class="btn btn-outline" id="gate-home-btn">Về trang chủ</button>
        </div>
      </div>
    `;
    document.getElementById("gate-login-btn").addEventListener("click", openLoginModal);
    document.getElementById("gate-home-btn").addEventListener("click", () => navigate("/home"));
  }

  // --- VIEW 1: TRANG CHỦ ---
  function renderHome(root) {
    const r = state.robot;
    root.innerHTML = `
      <div class="stack-lg">
        <section class="hero-panel">
          <div class="hero-copy">
            <div class="hero-eyebrow">${ICONS.spark}<span>Robot tự hành TTTM MegaMall</span></div>
            <h2 class="hero-title">Xin chào! Bé Robi đã sẵn sàng phục vụ quý khách</h2>
            <p class="hero-desc">
              Hỗ trợ nhận đồ ăn tận bàn bằng mã PIN an toàn, tra cứu đường đi trên bản đồ Tầng 1 và trò chuyện trực tiếp cùng trợ lý thông minh.
            </p>
            <div class="hero-actions">
              <button type="button" class="btn btn-white" data-go="/don-hang">${ICONS.package}<span>Quản lý giao hàng</span></button>
              <button type="button" class="btn btn-glass" data-go="/dieu-hanh">${ICONS.gamepad}<span>Điều khiển robot</span></button>
            </div>
          </div>
          <div class="oled-face-box">
            <svg id="oled-face-svg" viewBox="0 0 96 54">${renderOledFacePaths(r.emotion)}</svg>
            <span class="oled-caption" id="oled-emotion-text">${emotionToVietnamese(r.emotion)}</span>
          </div>
        </section>

        <section class="grid-4">
          <div class="stat-card">
            <div class="stat-icon teal">${ICONS.battery}</div>
            <div>
              <div class="stat-label">Dung lượng pin</div>
              <div class="stat-value" id="home-battery">${r.battery_percent}%</div>
              <div class="stat-note" id="home-voltage">${Number(r.battery_voltage).toFixed(2)} V • Pin 3S2P</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-icon blue">${ICONS.pin}</div>
            <div>
              <div class="stat-label">Vị trí hiện tại</div>
              <div class="stat-value" style="font-size:15.5px" id="home-location">${escapeHtml(r.current_location)}</div>
              <div class="stat-note" id="home-direction">${escapeHtml(r.direction)}</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-icon amber">${ICONS.package}</div>
            <div>
              <div class="stat-label">Khay đặt đồ</div>
              <div class="stat-value" style="font-size:15.5px">Trên nóc robot</div>
              <div class="stat-note">Đặt đồ trực tiếp • Phục vụ tận bàn</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-icon blue">${ICONS.shield}</div>
            <div>
              <div class="stat-label">Cảm biến né vật cản</div>
              <div class="stat-value" id="home-obstacle">${escapeHtml(r.obstacle_status)}</div>
              <div class="stat-note" id="home-obstacle-cm">Khoảng cách vật cản: ${Number(r.obstacle_cm).toFixed(0)} cm</div>
            </div>
          </div>
        </section>

        <section class="grid-3">
          <button type="button" class="action-tile" data-go="/don-hang">
            <div class="stat-icon blue">${ICONS.package}</div>
            <div>
              <h3>Quản lý giao hàng</h3>
              <p>Tạo đơn giao đồ ăn đặt trên nóc robot và xác nhận hoàn tất giao hàng 1 chạm.</p>
            </div>
          </button>
          <button type="button" class="action-tile" data-go="/map">
            <div class="stat-icon teal">${ICONS.map}</div>
            <div>
              <h3>Bản đồ Tầng 1 trực quan</h3>
              <p>Xem vị trí thực tế của Bé Robi và các gian hàng Highlands, Phúc Long, Zara, Uniqlo, MegaMarket.</p>
            </div>
          </button>
          <button type="button" class="action-tile" data-go="/chat">
            <div class="stat-icon amber">${ICONS.chat}</div>
            <div>
              <h3>Trò chuyện với Bé Robi</h3>
              <p>Hỏi đường đến nhà vệ sinh, quầy lễ tân, quán cà phê hoặc tra cứu tiến độ đơn hàng.</p>
            </div>
          </button>
        </section>
      </div>
    `;

    root.querySelectorAll("[data-go]").forEach(btn => {
      btn.addEventListener("click", () => navigate(btn.dataset.go));
    });
  }

  let lastNotifSig = "";

  async function pollNotifications() {
    try {
      const data = await apiRequest("/api/notifications", { method: "GET" });
      const list = data.notifications || [];
      state.notifications = list;
      state.unreadNotifs = data.unread_count || 0;

      // Hiện Toast ngay khi có thông báo MỚI chưa đọc cho tài khoản đang đăng nhập
      const isInitial = state.seenNotifIds.size === 0;
      list.forEach(n => {
        if (!state.seenNotifIds.has(n.id)) {
          state.seenNotifIds.add(n.id);
          if (!isInitial && !n.read) {
            showToast(`${n.title} — ${n.message}`, n.level === "success" ? "success" : n.level === "warning" ? "warning" : "info");
          }
        }
      });

      renderNotificationBox();
    } catch (_) {}
  }

  function renderNotificationBox() {
    const host = document.getElementById("station-notif-box");
    if (!host) return;
    const list = state.notifications || [];
    const sig = JSON.stringify(list.slice(0, 4).map(n => [n.id, n.read]));
    if (sig === lastNotifSig) return;
    lastNotifSig = sig;

    if (!list.length) {
      host.innerHTML = "";
      return;
    }

    const unreadBadge = state.unreadNotifs > 0
      ? `<span class="badge badge-amber">${state.unreadNotifs} mới</span>`
      : `<span class="badge badge-gray">Đã đọc</span>`;

    host.innerHTML = `
      <div class="notif-banner">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px">
          <div style="display:flex;align-items:center;gap:8px;font-weight:700;font-size:13.5px;color:var(--ink)">
            <span>Thông báo ${state.user && state.user.station ? `— ${escapeHtml(state.user.station)}` : "hệ thống"}</span>
            ${unreadBadge}
          </div>
          ${state.unreadNotifs > 0 ? `<button type="button" class="btn btn-outline btn-sm" id="btn-mark-notif-read" style="background:#fff">Đánh dấu đã đọc</button>` : ""}
        </div>
        ${list.slice(0, 3).map(n => `
          <div class="notif-item ${n.read ? "" : "unread"}">
            <div>
              <div style="font-weight:700;color:var(--ink)">${escapeHtml(n.title)}</div>
              <div style="color:var(--ink-secondary)">${escapeHtml(n.message)}</div>
            </div>
            <span style="font-size:11.5px;color:var(--ink-muted);white-space:nowrap">${escapeHtml(n.time || "")}</span>
          </div>
        `).join("")}
      </div>
    `;

    const btnRead = document.getElementById("btn-mark-notif-read");
    if (btnRead) {
      btnRead.addEventListener("click", async () => {
        try {
          await apiRequest("/api/notifications/read", { method: "POST", body: JSON.stringify({}) });
          state.unreadNotifs = 0;
          lastNotifSig = "";
          await pollNotifications();
        } catch (_) {}
      });
    }
  }

  // --- VIEW 2: GIAO BƯU PHẨM ĐƠN GIẢN HÓA (FLOW 4 BƯỚC + THÔNG BÁO THEO ĐIỂM TRẠM) ---
  async function renderDeliveryView(root) {
    lastNotifSig = "";
    lastDeliveryRenderSig = "";
    const userStation = (state.user && state.user.station) ? state.user.station : "";
    const defaultPickup = STORE_OPTIONS.includes(userStation) ? userStation : "Điểm chính";
    const defaultDropoff = STORE_OPTIONS.find(s => s !== defaultPickup) || "Điểm phụ 1";

    const storeOptionsHtml = (selected) => STORE_OPTIONS.map(s =>
      `<option value="${s}" ${s === selected ? "selected" : ""}>${s}</option>`
    ).join("");

    root.innerHTML = `
      <div class="stack-lg">
        <!-- THÔNG BÁO CHO TÀI KHOẢN ĐIỂM TRẠM -->
        <div id="station-notif-box"></div>

        <div class="grid-2">
          <!-- TẠO ĐƠN NHANH (TỐI GIẢN) -->
          <div class="card">
            <div class="card-header">
              <h2 class="card-title">${ICONS.plus}<span>Tạo đơn giao nhanh</span></h2>
              ${userStation ? `<span class="badge badge-blue">${escapeHtml(userStation)}</span>` : ""}
            </div>
            <div id="mission-form-alert" class="alert-box hidden"></div>
            <form id="create-mission-form" class="form-stack">
              <div class="grid-2" style="gap:10px">
                <div class="field">
                  <label for="m-store">Điểm lấy</label>
                  <select id="m-store">${storeOptionsHtml(defaultPickup)}</select>
                </div>
                <div class="field">
                  <label for="m-dest">Điểm giao</label>
                  <select id="m-dest">${storeOptionsHtml(defaultDropoff)}</select>
                </div>
              </div>
              <div class="field">
                <label for="m-item">Bưu phẩm</label>
                <input type="text" id="m-item" placeholder="VD: Hồ sơ, bưu kiện nhỏ..." required>
              </div>
              <button type="submit" class="btn btn-primary btn-full">${ICONS.send}<span>Gọi robot đến điểm lấy</span></button>
            </form>
          </div>

          <!-- ĐƠN ĐANG CHẠY & NÚT XÁC NHẬN THEO TỪNG BƯỚC -->
          <div class="card">
            <div class="card-header">
              <h2 class="card-title">${ICONS.package}<span>Đơn đang thực hiện</span></h2>
              <button type="button" class="btn btn-outline btn-sm" id="btn-refresh-delivery">Làm mới</button>
            </div>
            <div id="pickup-feedback" class="alert-box hidden"></div>
            <div id="pickup-list" class="stack-md">
              <p class="muted-text">Đang tải...</p>
            </div>
          </div>
        </div>

        <!-- LỊCH SỬ GỌN NHẸ -->
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">${ICONS.list}<span>Lịch sử đơn hàng</span></h2>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Mã đơn</th>
                  <th>Tuyến giao</th>
                  <th>Bưu phẩm</th>
                  <th>Trạng thái</th>
                </tr>
              </thead>
              <tbody id="missions-tbody">
                <tr><td colspan="4" class="muted-text">Đang tải...</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    document.getElementById("btn-refresh-delivery").addEventListener("click", () => {
      loadDeliveryData(true);
      pollNotifications();
    });

    document.getElementById("create-mission-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const alertEl = document.getElementById("mission-form-alert");
      const store = document.getElementById("m-store").value;
      const destination = document.getElementById("m-dest").value;
      if (store === destination) {
        showInlineAlert(alertEl, "Điểm lấy và điểm giao không được trùng nhau.", "error");
        return;
      }
      try {
        const payload = {
          store,
          destination,
          item: document.getElementById("m-item").value.trim(),
          receiver: `Nhân viên ${destination}`
        };
        const res = await apiRequest("/api/missions/create", {
          method: "POST",
          body: JSON.stringify(payload)
        });
        document.getElementById("m-item").value = "";
        showInlineAlert(alertEl, res.message || `Đã gọi robot đến ${store}.`, "success");
        showToast(res.message || "Đã tạo đơn giao bưu phẩm.", "success");
        await loadDeliveryData(true);
        await pollNotifications();
        refreshTelemetry();
      } catch (err) {
        showInlineAlert(alertEl, err.message, "error");
      }
    });

    await Promise.all([loadDeliveryData(true), pollNotifications()]);

    const listEl = document.getElementById("pickup-list");
    const fbEl = document.getElementById("pickup-feedback");
    listEl.addEventListener("click", async (e) => {
      const viewMapBtn = e.target.closest("[data-view-map]");
      if (viewMapBtn) {
        navigate("/map");
        return;
      }

      const loadedBtn = e.target.closest("[data-loaded-mission]");
      if (loadedBtn && !loadedBtn.disabled) {
        const mid = loadedBtn.dataset.loadedMission;
        loadedBtn.disabled = true;
        loadedBtn.textContent = "Đang xác nhận...";
        try {
          const res = await apiRequest("/api/missions/loaded", {
            method: "POST",
            body: JSON.stringify({ missionId: mid })
          });
          showInlineAlert(fbEl, res.message || "Robot đang đi giao!", "success");
          showToast(res.message || "Robot bắt đầu đi giao.", "success");
          await loadDeliveryData(true);
          await pollNotifications();
          refreshTelemetry();
        } catch (err) {
          loadedBtn.disabled = false;
          showInlineAlert(fbEl, err.message, "error");
          await loadDeliveryData(true);
        }
        return;
      }

      const completeBtn = e.target.closest("[data-complete-mission]");
      if (completeBtn && !completeBtn.disabled) {
        const mid = completeBtn.dataset.completeMission;
        completeBtn.disabled = true;
        completeBtn.textContent = "Đang hoàn tất...";
        try {
          const res = await apiRequest("/api/missions/complete", {
            method: "POST",
            body: JSON.stringify({ missionId: mid })
          });
          showInlineAlert(fbEl, res.message || "Đã hoàn thành đơn!", "success");
          showToast(res.message || "Hoàn thành đơn! Robot đang về Điểm chính.", "success");
          await loadDeliveryData(true);
          await pollNotifications();
          refreshTelemetry();
        } catch (err) {
          completeBtn.disabled = false;
          showInlineAlert(fbEl, err.message, "error");
          await loadDeliveryData(true);
        }
      }
    });
  }

  function renderWorkflowStepper(step) {
    const labels = ["1. Đến lấy", "2. Đặt hàng", "3. Đi giao", "4. Nhận hàng"];
    return `
      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:5px;margin:4px 0">
        ${labels.map((lb, idx) => {
          const num = idx + 1;
          const done = step > num;
          const cur = step === num;
          const bg = done ? "var(--teal-soft)" : cur ? "var(--primary-soft)" : "#edf2f7";
          const fg = done ? "var(--teal)" : cur ? "var(--primary)" : "var(--ink-muted)";
          return `<div style="padding:5px 4px;border-radius:8px;background:${bg};color:${fg};font-size:11px;font-weight:700;text-align:center">${lb}</div>`;
        }).join("")}
      </div>
    `;
  }

  let lastDeliveryRenderSig = "";

  async function loadDeliveryData(force = false) {
    const listEl = document.getElementById("pickup-list");
    const tbody = document.getElementById("missions-tbody");
    const userStation = (state.user && state.user.station) ? state.user.station : "";

    try {
      const data = await apiRequest("/api/missions", { method: "GET" });
      state.missions = data.missions || [];
      const active = state.missions.filter(m => m.status !== "COMPLETED");

      const sig = JSON.stringify([userStation, state.missions.map(m => [m.id, m.status])]);
      if (!force && sig === lastDeliveryRenderSig) {
        document.querySelectorAll(".delivery-live-loc").forEach(el => {
          el.textContent = `${state.robot.current_location} (${state.robot.direction})`;
        });
        return;
      }
      lastDeliveryRenderSig = sig;

      if (listEl) {
        if (!active.length) {
          listEl.innerHTML = `
            <div style="text-align:center;padding:22px 14px;background:var(--surface-alt);border-radius:14px">
              <div style="font-weight:700;margin-bottom:4px">Không có đơn đang chạy</div>
              <div class="muted-text" style="font-size:13px">Tạo đơn mới để gọi robot đến lấy bưu phẩm.</div>
            </div>
          `;
        } else {
          listEl.innerHTML = active.map(m => {
            const st = MISSION_STATUS_VI[m.status] || { label: "Đang xử lý", cls: "badge-blue", step: 1 };
            const canConfirmPickup = !userStation || userStation === m.store;
            const canConfirmDropoff = !userStation || userStation === m.destination;

            let actionBtn = "";
            if (m.status === "GOING_TO_PICKUP" || m.status === "PENDING") {
              actionBtn = `<button type="button" class="btn btn-outline btn-sm" style="flex:1" disabled>Robot đang đến ${escapeHtml(m.store)}...</button>`;
            } else if (m.status === "AT_PICKUP") {
              if (canConfirmPickup) {
                actionBtn = `<button type="button" class="btn btn-sm btn-action-glow" style="flex:1" data-loaded-mission="${escapeHtml(m.id)}">${ICONS.check}<span>Xác nhận đã đặt hàng → Đi giao</span></button>`;
              } else {
                actionBtn = `<button type="button" class="btn btn-outline btn-sm" style="flex:1" disabled>Chờ ${escapeHtml(m.store)} đặt hàng & xác nhận...</button>`;
              }
            } else if (m.status === "GOING_TO_DROPOFF" || m.status === "EN_ROUTE") {
              actionBtn = `<button type="button" class="btn btn-outline btn-sm" style="flex:1" disabled>Robot đang giao đến ${escapeHtml(m.destination)}...</button>`;
            } else {
              if (canConfirmDropoff) {
                actionBtn = `<button type="button" class="btn btn-sm btn-action-glow-teal" style="flex:1" data-complete-mission="${escapeHtml(m.id)}">${ICONS.check}<span>Xác nhận đã nhận hàng → Hoàn thành</span></button>`;
              } else {
                actionBtn = `<button type="button" class="btn btn-outline btn-sm" style="flex:1" disabled>Chờ ${escapeHtml(m.destination)} xác nhận nhận hàng...</button>`;
              }
            }

            return `
              <div style="padding:14px 15px;border-radius:14px;background:var(--surface-alt);border:1px solid var(--border);display:flex;flex-direction:column;gap:8px">
                <div style="display:flex;align-items:center;justify-content:space-between;gap:8px">
                  <strong style="font-size:14.5px;color:var(--ink)">${escapeHtml(m.store)} → ${escapeHtml(m.destination)}</strong>
                  <span class="badge ${st.cls}">${st.label}</span>
                </div>
                <div style="font-size:13px;color:var(--ink-secondary)">
                  <strong>${escapeHtml(m.id)}</strong> • ${escapeHtml(m.item)}
                </div>
                <div style="font-size:12px;color:var(--ink-muted)">Robot: <strong class="delivery-live-loc">${escapeHtml(state.robot.current_location)} (${escapeHtml(state.robot.direction)})</strong></div>
                ${renderWorkflowStepper(st.step)}
                <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:2px">
                  ${actionBtn}
                  <button type="button" class="btn btn-soft btn-sm" data-view-map="1">${ICONS.map}<span>Bản đồ</span></button>
                </div>
              </div>
            `;
          }).join("");
        }
      }

      if (tbody) {
        if (!state.missions.length) {
          tbody.innerHTML = `<tr><td colspan="4" class="muted-text">Chưa có đơn hàng nào.</td></tr>`;
        } else {
          tbody.innerHTML = state.missions.slice(0, 15).map(m => {
            const st = MISSION_STATUS_VI[m.status] || { label: "Đang xử lý", cls: "badge-gray" };
            return `
              <tr>
                <td><strong>${escapeHtml(m.id)}</strong></td>
                <td>${escapeHtml(m.store)} → ${escapeHtml(m.destination)}</td>
                <td>${escapeHtml(m.item)}</td>
                <td><span class="badge ${st.cls}">${st.label}</span></td>
              </tr>
            `;
          }).join("");
        }
      }
    } catch (err) {
      if (listEl) listEl.innerHTML = `<div class="alert-box alert-error">${ICONS.alert}<span>${escapeHtml(err.message)}</span></div>`;
      if (tbody) tbody.innerHTML = `<tr><td colspan="4" class="muted-text">${escapeHtml(err.message)}</td></tr>`;
    }
  }

  function showInlineAlert(el, message, type) {
    if (!el) return;
    el.className = `alert-box alert-${type}`;
    el.innerHTML = `${type === "success" ? ICONS.check : ICONS.alert}<span>${escapeHtml(toFriendlyError(message))}</span>`;
    el.classList.remove("hidden");
  }

  // --- VIEW 3: BẢN ĐỒ TUYẾN LINE 1 ĐIỂM CHÍNH + 2 ĐIỂM PHỤ ---
  const WORLD_W = 1200;
  const WORLD_H = 760;

  // 3 điểm trạm gọn đẹp, KHÔNG cắt ngang hay che chữ trên vạch line
  const MALL_PLACES = [
    {
      id: "MAIN",
      nodeId: "MAIN",
      name: "Điểm chính",
      sub: "Trạm gốc",
      category: "main",
      iconType: "info",
      color: "#1a73e8",
      fill: "#eaf2ff",
      x: 918,
      y: 256,
      w: 164,
      h: 92,
      labelX: 1000,
      labelY: 306
    },
    {
      id: "SUB_1",
      nodeId: "SUB_1",
      name: "Điểm phụ 1",
      sub: "Ngã rẽ 1",
      category: "sub",
      iconType: "bag",
      color: "#0f9d58",
      fill: "#eaf8f2",
      x: 508,
      y: 590,
      w: 164,
      h: 88,
      labelX: 590,
      labelY: 638
    },
    {
      id: "SUB_2",
      nodeId: "SUB_2",
      name: "Điểm phụ 2",
      sub: "Ngã rẽ 2",
      category: "sub",
      iconType: "bag",
      color: "#e8710a",
      fill: "#fef4e8",
      x: 118,
      y: 590,
      w: 164,
      h: 88,
      labelX: 200,
      labelY: 638
    }
  ];

  const MALL_ISLANDS = [];
  const DINING_TABLES = [];

  // Đồ thị tuyến line chuẩn (khớp 100% autonomous_navigator.py và sơ đồ ảnh)
  const DEFAULT_MALL_GRAPH = {
    nodes: {
      MAIN:   { x: 1000, y: 220, label: "Điểm chính", is_junction: false },
      J_MID:  { x: 590,  y: 220, label: "Ngã rẽ 1",   is_junction: true },
      J_LEFT: { x: 200,  y: 220, label: "Ngã rẽ 2",   is_junction: true },
      SUB_1:  { x: 590,  y: 560, label: "Điểm phụ 1", is_junction: false },
      SUB_2:  { x: 200,  y: 560, label: "Điểm phụ 2", is_junction: false }
    },
    edges: [
      ["MAIN", "J_MID"],
      ["J_MID", "J_LEFT"],
      ["J_MID", "SUB_1"],
      ["J_LEFT", "SUB_2"]
    ]
  };

  function getActiveGraph() {
    if (state.mapGraph && state.mapGraph.nodes && state.mapGraph.nodes.MAIN) {
      return state.mapGraph;
    }
    return DEFAULT_MALL_GRAPH;
  }

  function computeShortestPathClient(startNodeId, goalNodeId) {
    const g = getActiveGraph();
    const nodes = g.nodes || {};
    const edges = g.edges || [];
    if (!nodes[startNodeId] || !nodes[goalNodeId]) return [];
    if (startNodeId === goalNodeId) return [startNodeId];
    const adj = {};
    Object.keys(nodes).forEach(k => (adj[k] = []));
    edges.forEach(([u, v]) => {
      if (adj[u] && adj[v]) {
        adj[u].push(v);
        adj[v].push(u);
      }
    });
    const q = [[startNodeId]];
    const seen = new Set([startNodeId]);
    while (q.length) {
      const path = q.shift();
      const cur = path[path.length - 1];
      for (const nb of (adj[cur] || [])) {
        if (nb === goalNodeId) return path.concat(nb);
        if (!seen.has(nb)) {
          seen.add(nb);
          q.push(path.concat(nb));
        }
      }
    }
    return [];
  }

  function findNearestNodeClient(x, y) {
    const nodes = getActiveGraph().nodes || {};
    let best = "MAIN";
    let bestD = Infinity;
    Object.entries(nodes).forEach(([id, nd]) => {
      const d = Math.hypot(nd.x - x, nd.y - y);
      if (d < bestD) { bestD = d; best = id; }
    });
    return best;
  }

  function drawPoiGlyph(ctx, type, cx, cy) {
    ctx.save();
    ctx.strokeStyle = "#ffffff";
    ctx.fillStyle = "#ffffff";
    ctx.lineWidth = 1.8;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";

    if (type === "cup") {
      // Cốc cà phê gọn cân giữa
      ctx.beginPath();
      ctx.roundRect(cx - 5, cy - 3, 8, 7, 2);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(cx + 3.5, cy + 0.5, 2.2, -Math.PI / 2, Math.PI / 2);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(cx - 6, cy + 5.5);
      ctx.lineTo(cx + 5, cy + 5.5);
      ctx.stroke();
    } else if (type === "bag") {
      // Túi mua sắm cân giữa
      ctx.beginPath();
      ctx.roundRect(cx - 5, cy - 2, 10, 7.5, 1.8);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(cx, cy - 2, 3, Math.PI, 0);
      ctx.stroke();
    } else if (type === "cart") {
      // Giỏ siêu thị
      ctx.beginPath();
      ctx.moveTo(cx - 6, cy - 4);
      ctx.lineTo(cx - 4, cy - 4);
      ctx.lineTo(cx - 2.5, cy + 2);
      ctx.lineTo(cx + 4.5, cy + 2);
      ctx.lineTo(cx + 5.8, cy - 2.5);
      ctx.lineTo(cx - 3.5, cy - 2.5);
      ctx.stroke();
      ctx.beginPath(); ctx.arc(cx - 1.5, cy + 5, 1.2, 0, Math.PI * 2); ctx.fill();
      ctx.beginPath(); ctx.arc(cx + 3.5, cy + 5, 1.2, 0, Math.PI * 2); ctx.fill();
    } else if (type === "info") {
      ctx.beginPath(); ctx.arc(cx, cy - 3.5, 1.2, 0, Math.PI * 2); ctx.fill();
      ctx.beginPath(); ctx.moveTo(cx, cy - 0.5); ctx.lineTo(cx, cy + 5); ctx.stroke();
    } else {
      // Tiện ích WC / thang máy
      ctx.beginPath(); ctx.arc(cx - 2.5, cy - 3.5, 1.4, 0, Math.PI * 2); ctx.fill();
      ctx.beginPath(); ctx.arc(cx + 2.5, cy - 3.5, 1.4, 0, Math.PI * 2); ctx.fill();
      ctx.beginPath();
      ctx.moveTo(cx - 2.5, cy - 1); ctx.lineTo(cx - 2.5, cy + 4.5);
      ctx.moveTo(cx + 2.5, cy - 1); ctx.lineTo(cx + 2.5, cy + 4.5);
      ctx.stroke();
    }
    ctx.restore();
  }

  function clampCamera(canvas) {
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return;

    // Dùng Math.min (CONTAIN) để toàn bộ bản đồ 3 điểm luôn hiện đầy đủ trên cả điện thoại dọc lẫn PC!
    const minScale = Math.min(rect.width / WORLD_W, rect.height / WORLD_H);
    const maxScale = minScale * 2.4;
    state.mapCam.targetScale = Math.max(minScale, Math.min(maxScale, state.mapCam.targetScale));

    const s = state.mapCam.targetScale;
    const mapW = WORLD_W * s;
    const mapH = WORLD_H * s;

    if (mapW > rect.width) {
      state.mapCam.targetTx = Math.max(rect.width - mapW, Math.min(0, state.mapCam.targetTx));
    } else {
      state.mapCam.targetTx = (rect.width - mapW) / 2;
    }

    if (mapH > rect.height) {
      state.mapCam.targetTy = Math.max(rect.height - mapH, Math.min(0, state.mapCam.targetTy));
    } else {
      state.mapCam.targetTy = (rect.height - mapH) / 2;
    }
  }

  function fitMapCamera(canvas) {
    const rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const scale = Math.min(rect.width / WORLD_W, rect.height / WORLD_H);
    const tx = (rect.width - WORLD_W * scale) / 2;
    const ty = (rect.height - WORLD_H * scale) / 2;
    state.mapCam.scale = state.mapCam.targetScale = scale;
    state.mapCam.tx = state.mapCam.targetTx = tx;
    state.mapCam.ty = state.mapCam.targetTy = ty;
    state.mapCam.initialized = true;
    clampCamera(canvas);
    state.mapCam.tx = state.mapCam.targetTx;
    state.mapCam.ty = state.mapCam.targetTy;
  }

  function focusCameraOnWorldPoint(wx, wy, zoomMultiplier = 1.15) {
    const canvas = document.getElementById("mall-map-canvas");
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const minScale = Math.min(rect.width / WORLD_W, rect.height / WORLD_H);
    const nextScale = Math.max(minScale, Math.min(minScale * 2.4, minScale * zoomMultiplier));
    state.mapCam.targetScale = nextScale;
    state.mapCam.targetTx = rect.width / 2 - wx * nextScale;
    state.mapCam.targetTy = rect.height / 2 - wy * nextScale;
    clampCamera(canvas);
  }

  function screenToWorld(clientX, clientY) {
    const canvas = document.getElementById("mall-map-canvas");
    const rect = canvas.getBoundingClientRect();
    const sx = clientX - rect.left;
    const sy = clientY - rect.top;
    return {
      x: (sx - state.mapCam.tx) / state.mapCam.scale,
      y: (sy - state.mapCam.ty) / state.mapCam.scale
    };
  }

  async function renderMapView(root) {
    if (state.mapRafId) {
      cancelAnimationFrame(state.mapRafId);
      state.mapRafId = null;
    }

    root.innerHTML = `
      <div class="map-page-layout">
        <!-- 1. THANH TRẠNG THÁI GỌN PHÍA TRÊN (KHÔNG CHE BẢN ĐỒ) -->
        <div class="map-status-strip">
          <div class="map-status-left">
            <span class="status-dot online" style="width:8px;height:8px;box-shadow:none"></span>
            <span id="home-location">${escapeHtml(state.robot.current_location)}</span>
            <span style="color:var(--ink-muted)">•</span>
            <span id="home-direction" style="color:var(--primary)">${escapeHtml(state.robot.direction)}</span>
          </div>
          <span id="map-live-dist" class="badge badge-gray">${Number(state.robot.obstacle_cm ?? 45).toFixed(0)} cm</span>
        </div>

        <!-- 2. KHUNG BẢN ĐỒ SẠCH 100% (CHỈ CÓ 2 NÚT ZOOM GÓC PHẢI) -->
        <div class="gmap-shell" id="gmap-shell">
          <canvas id="mall-map-canvas"></canvas>
          <div class="gmap-controls" style="top:12px;bottom:auto;right:12px">
            <button type="button" class="gmap-fab" id="btn-recenter-robot" title="Căn giữa bản đồ" style="width:36px;height:36px">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M12 2v4m0 12v4M2 12h4m12 0h4"/></svg>
            </button>
            <div class="gmap-zoom-group">
              <button type="button" class="gmap-zoom-btn" id="btn-zoom-in" title="Phóng to" style="width:36px;height:32px">+</button>
              <button type="button" class="gmap-zoom-btn" id="btn-zoom-out" title="Thu nhỏ" style="width:36px;height:32px">−</button>
            </div>
          </div>
        </div>

        <!-- 3. BẢNG ĐIỀU KHIỂN DƯỚI BẢN ĐỒ (RÕ RÀNG, DỄ BẤM TRÊN ĐIỆN THOẠI) -->
        <div class="map-dock-panel">
          <div style="font-size:12.5px;font-weight:700;color:var(--ink-secondary)">Chọn điểm để điều robot tự động di chuyển:</div>
          <div class="map-station-grid">
            <button type="button" class="map-station-btn" data-direct-go="Điểm chính">
              <span>Điểm chính</span>
              <small>Trạm gốc</small>
            </button>
            <button type="button" class="map-station-btn" data-direct-go="Điểm phụ 1">
              <span>Điểm phụ 1</span>
              <small>Ngã rẽ 1</small>
            </button>
            <button type="button" class="map-station-btn" data-direct-go="Điểm phụ 2">
              <span>Điểm phụ 2</span>
              <small>Ngã rẽ 2</small>
            </button>
          </div>

          ${isStaff() ? `
            <div class="map-action-row">
              <button type="button" class="btn btn-danger btn-sm" id="btn-map-stop">${ICONS.stop}<span>Dừng robot</span></button>
              <button type="button" class="btn btn-outline btn-sm" id="btn-map-patrol">${ICONS.nav}<span>Tuần tra 3 điểm</span></button>
            </div>
            <div style="display:flex;gap:8px;align-items:center;padding-top:4px;border-top:1px solid var(--border)">
              <select id="select-init-station" style="flex:1;padding:8px 10px;border-radius:10px;border:1px solid var(--border);font-size:13px;background:#fff;color:var(--ink)">
                <option value="Điểm chính">Đặt ban đầu: Điểm chính</option>
                <option value="Điểm phụ 1">Đặt ban đầu: Điểm phụ 1</option>
                <option value="Điểm phụ 2">Đặt ban đầu: Điểm phụ 2</option>
              </select>
              <button type="button" class="btn btn-soft btn-sm" id="btn-set-init-station">${ICONS.pin}<span>Đặt vị trí</span></button>
            </div>
          ` : ""}
        </div>
      </div>
    `;

    try {
      state.mapGraph = await apiRequest("/api/map/graph", { method: "GET" });
    } catch (_) {}

    const canvas = document.getElementById("mall-map-canvas");
    state.renderPose.x = Number(state.robot.map_x || 1000);
    state.renderPose.y = Number(state.robot.map_y || 220);
    state.renderPose.heading = Number(state.robot.heading ?? 270);
    state.mapCam.initialized = false;
    fitMapCamera(canvas);
    startMapAnimationLoop();

    // Điều robot trực tiếp khi bấm 1 trong 3 nút điểm trạm
    root.querySelectorAll("[data-direct-go]").forEach(btn => {
      btn.addEventListener("click", async () => {
        const targetName = btn.dataset.directGo;
        root.querySelectorAll("[data-direct-go]").forEach(b => b.classList.toggle("active", b === btn));
        try {
          const res = await apiRequest("/api/nav/start", {
            method: "POST",
            body: JSON.stringify({ target: targetName })
          });
          if (Array.isArray(res.path)) state.navPath = res.path;
          showToast(`Robot đang di chuyển đến ${targetName}.`, "success");
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });

    // Zoom & Căn giữa bản đồ
    const zoomBy = (factor) => {
      const rect = canvas.getBoundingClientRect();
      const cx = rect.width / 2;
      const cy = rect.height / 2;
      const minScale = Math.min(rect.width / WORLD_W, rect.height / WORLD_H);
      const next = Math.max(minScale, Math.min(minScale * 2.4, state.mapCam.targetScale * factor));
      const ratio = next / state.mapCam.targetScale;
      state.mapCam.targetTx = cx - (cx - state.mapCam.targetTx) * ratio;
      state.mapCam.targetTy = cy - (cy - state.mapCam.targetTy) * ratio;
      state.mapCam.targetScale = next;
      clampCamera(canvas);
    };

    document.getElementById("btn-zoom-in").addEventListener("click", () => zoomBy(1.25));
    document.getElementById("btn-zoom-out").addEventListener("click", () => zoomBy(0.8));
    document.getElementById("btn-recenter-robot").addEventListener("click", () => fitMapCamera(canvas));

    // Pan + Chạm trực tiếp điểm trên bản đồ để điều robot tới đó
    let dragging = false;
    let moved = false;
    let startX = 0, startY = 0, origTx = 0, origTy = 0;

    canvas.addEventListener("pointerdown", (e) => {
      dragging = true;
      moved = false;
      startX = e.clientX;
      startY = e.clientY;
      origTx = state.mapCam.targetTx;
      origTy = state.mapCam.targetTy;
      canvas.setPointerCapture(e.pointerId);
      canvas.classList.add("dragging");
    });

    canvas.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      const dx = e.clientX - startX;
      const dy = e.clientY - startY;
      if (Math.hypot(dx, dy) > 5) moved = true;
      state.mapCam.targetTx = origTx + dx;
      state.mapCam.targetTy = origTy + dy;
      clampCamera(canvas);
    });

    canvas.addEventListener("pointerup", async (e) => {
      if (!dragging) return;
      dragging = false;
      canvas.classList.remove("dragging");
      if (moved) return;

      const pt = screenToWorld(e.clientX, e.clientY);

      if (isStaff() && state.obstaclePlaceMode) {
        try {
          const res = await apiRequest("/api/nav/obstacle", {
            method: "POST",
            body: JSON.stringify({ x: Math.round(pt.x), y: Math.round(pt.y), r: 18 })
          });
          if (Array.isArray(res.obstacles)) state.obstacles = res.obstacles;
          showToast("Đã đặt vật cản thử nghiệm trên lối đi.", "info");
        } catch (err) {
          showToast(err.message, "error");
        }
        return;
      }

      const hit = MALL_PLACES.find(p => pt.x >= p.x && pt.x <= p.x + p.w && pt.y >= p.y && pt.y <= p.y + p.h);
      if (hit) {
        try {
          const res = await apiRequest("/api/nav/start", {
            method: "POST",
            body: JSON.stringify({ target: hit.name })
          });
          if (Array.isArray(res.path)) state.navPath = res.path;
          showToast(`Robot đang di chuyển đến ${hit.name}.`, "success");
        } catch (err) {
          showToast(err.message, "error");
        }
      }
    });

    canvas.addEventListener("wheel", (e) => {
      e.preventDefault();
      zoomBy(e.deltaY < 0 ? 1.14 : 0.88);
    }, { passive: false });

    if (isStaff()) {
      document.getElementById("btn-map-patrol").addEventListener("click", async () => {
        try {
          await apiRequest("/api/nav/start", { method: "POST", body: JSON.stringify({ patrol: true }) });
          showToast("Robot đang tuần tra qua 3 điểm.", "success");
        } catch (err) {
          showToast(err.message, "error");
        }
      });

      document.getElementById("btn-map-stop").addEventListener("click", async () => {
        try {
          await apiRequest("/api/nav/stop", { method: "POST", body: JSON.stringify({}) });
          state.navPath = [];
          showToast("Đã dừng robot.", "info");
        } catch (err) {
          showToast(err.message, "error");
        }
      });

      const btnSetInit = document.getElementById("btn-set-init-station");
      const selInit = document.getElementById("select-init-station");
      if (btnSetInit && selInit) {
        if (state.user && state.user.station && STORE_OPTIONS.includes(state.user.station)) {
          selInit.value = state.user.station;
        }
        btnSetInit.addEventListener("click", async () => {
          const station = selInit.value;
          try {
            const res = await apiRequest("/api/nav/set_position", {
              method: "POST",
              body: JSON.stringify({ station })
            });
            state.navPath = [];
            if (typeof res.map_x === "number") state.robot.map_x = state.renderPose.x = res.map_x;
            if (typeof res.map_y === "number") state.robot.map_y = state.renderPose.y = res.map_y;
            if (typeof res.heading === "number") state.robot.heading = state.renderPose.heading = res.heading;
            showToast(res.message || `Đã đặt vị trí ban đầu tại ${station}.`, "success");
            refreshTelemetry();
          } catch (err) {
            showToast(err.message, "error");
          }
        });
      }
    }
  }

  function selectPlaceOnMap(placeId) {
    const place = MALL_PLACES.find(p => p.id === placeId);
    if (!place) return;
    state.selectedPlaceId = place.id;
    const startNode = findNearestNodeClient(state.renderPose.x, state.renderPose.y);
    state.previewPath = computeShortestPathClient(startNode, place.nodeId);
    focusCameraOnWorldPoint(place.labelX, place.labelY, 1.18);
    renderPlaceSheet();
  }

  function renderPlaceSheet() {
    const host = document.getElementById("gmap-place-sheet");
    if (!host) return;
    const place = MALL_PLACES.find(p => p.id === state.selectedPlaceId);
    if (!place) {
      host.innerHTML = "";
      return;
    }

    const distMeters = Math.max(4, Math.round(Math.hypot(place.labelX - state.renderPose.x, place.labelY - state.renderPose.y) / 14));
    host.innerHTML = `
      <div class="gmap-place-card">
        <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:10px;margin-bottom:8px">
          <div>
            <div style="font-family:var(--font-display);font-weight:800;font-size:16px;color:var(--ink)">${escapeHtml(place.name)}</div>
            <div style="font-size:13px;color:var(--ink-muted)">${escapeHtml(place.sub)} • Cách Bé Robi ~${distMeters} m</div>
          </div>
          <button type="button" class="icon-btn" id="btn-close-place" aria-label="Đóng">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <button type="button" class="btn btn-primary btn-sm" id="btn-go-robot-place">
            ${ICONS.nav}<span>${isStaff() ? "Điều robot tới đây" : "Nhờ Bé Robi dẫn đường"}</span>
          </button>
          <span class="badge badge-teal">Đang mở cửa</span>
        </div>
      </div>
    `;

    document.getElementById("btn-close-place").addEventListener("click", () => {
      state.selectedPlaceId = null;
      state.previewPath = [];
      renderPlaceSheet();
    });

    const btnGo = document.getElementById("btn-go-robot-place");
    if (btnGo) {
      btnGo.addEventListener("click", async () => {
        try {
          const res = await apiRequest("/api/nav/start", {
            method: "POST",
            body: JSON.stringify({ target: place.name })
          });
          if (Array.isArray(res.path)) state.navPath = res.path;
          showToast(`Bé Robi đang tự hành đến ${place.name}.`, "success");
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    }
  }

  function startMapAnimationLoop() {
    const tick = (ts) => {
      if (state.route !== "/map") {
        state.mapRafId = null;
        return;
      }
      const tx = Number(state.robot.map_x || 1000);
      const ty = Number(state.robot.map_y || 220);
      const th = Number(state.robot.heading ?? 270);

      state.renderPose.x += (tx - state.renderPose.x) * 0.34;
      state.renderPose.y += (ty - state.renderPose.y) * 0.34;
      let dh = ((th - state.renderPose.heading + 540) % 360) - 180;
      state.renderPose.heading = (state.renderPose.heading + dh * 0.34 + 360) % 360;

      state.mapCam.scale += (state.mapCam.targetScale - state.mapCam.scale) * 0.18;
      state.mapCam.tx += (state.mapCam.targetTx - state.mapCam.tx) * 0.18;
      state.mapCam.ty += (state.mapCam.targetTy - state.mapCam.ty) * 0.18;

      drawMallMap(ts || 0);
      state.mapRafId = requestAnimationFrame(tick);
    };
    state.mapRafId = requestAnimationFrame(tick);
  }

  function orthogonalizePoints(rawPts) {
    if (!rawPts || rawPts.length < 2) return rawPts || [];
    const out = [rawPts[0]];
    for (let i = 1; i < rawPts.length; i++) {
      const prev = out[out.length - 1];
      const curr = rawPts[i];
      const dx = Math.abs(curr.x - prev.x);
      const dy = Math.abs(curr.y - prev.y);
      if (dx < 1 && dy < 1) continue;
      if (dx >= 1 && dy >= 1) {
        const next = rawPts[i + 1];
        const preferVertFirst = next ? Math.abs(next.y - curr.y) < Math.abs(next.x - curr.x) : (dy >= dx);
        const elbow = preferVertFirst ? { x: prev.x, y: curr.y } : { x: curr.x, y: prev.y };
        out.push(elbow);
      }
      out.push(curr);
    }
    // Loại bỏ mọi điểm thừa thẳng hàng hoặc quay ngược (hết hoàn toàn đầu lòi T-stub)
    const clean = [];
    for (const pt of out) {
      while (clean.length >= 2) {
        const a = clean[clean.length - 2];
        const b = clean[clean.length - 1];
        const sameH = Math.abs(a.y - b.y) < 1 && Math.abs(b.y - pt.y) < 1;
        const sameV = Math.abs(a.x - b.x) < 1 && Math.abs(b.x - pt.x) < 1;
        if (sameH || sameV) {
          clean.pop();
        } else {
          break;
        }
      }
      const last = clean[clean.length - 1];
      if (!last || Math.hypot(pt.x - last.x, pt.y - last.y) >= 1) {
        clean.push(pt);
      }
    }
    return clean;
  }

  function drawMallMap(ts = 0) {
    const canvas = document.getElementById("mall-map-canvas");
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const targetW = Math.round(rect.width * dpr);
    const targetH = Math.round(rect.height * dpr);
    if (canvas.width !== targetW || canvas.height !== targetH) {
      canvas.width = targetW;
      canvas.height = targetH;
      if (!state.mapCam.initialized) fitMapCamera(canvas);
    }

    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";

    // Nền sạch chuẩn Google Maps Indoor (không vẽ hình thừa ngoài tòa nhà)
    ctx.fillStyle = "#eaeef4";
    ctx.fillRect(0, 0, rect.width, rect.height);

    ctx.save();
    ctx.translate(state.mapCam.tx, state.mapCam.ty);
    ctx.scale(state.mapCam.scale, state.mapCam.scale);

    // 1. Khối tòa nhà TTTM MegaMall sạch, mềm mại (lối đi trắng thoáng)
    ctx.save();
    ctx.shadowColor = "rgba(15, 23, 42, 0.09)";
    ctx.shadowBlur = 28;
    ctx.shadowOffsetY = 8;
    ctx.fillStyle = "#ffffff";
    ctx.strokeStyle = "#d5dde8";
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.roundRect(38, 34, 1124, 666, 28);
    ctx.fill();
    ctx.stroke();
    ctx.restore();

    // 2. Vẽ tuyến vạch line đen thực tế theo đúng sơ đồ (1 Điểm chính + 2 Điểm phụ)
    const activeGraph = getActiveGraph();
    const graphNodes = activeGraph.nodes || {};
    const graphEdges = activeGraph.edges || [];

    // Nền hành lang nhạt dưới đường line
    ctx.save();
    ctx.strokeStyle = "#f1f5f9";
    ctx.lineWidth = 48;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    graphEdges.forEach(([u, v]) => {
      const pu = graphNodes[u], pv = graphNodes[v];
      if (!pu || !pv) return;
      ctx.beginPath();
      ctx.moveTo(pu.x, pu.y);
      ctx.lineTo(pv.x, pv.y);
      ctx.stroke();
    });

    // Vạch line đen chính để robot dò line
    ctx.strokeStyle = "#1e293b";
    ctx.lineWidth = 11;
    ctx.lineCap = "square";
    ctx.lineJoin = "miter";
    graphEdges.forEach(([u, v]) => {
      const pu = graphNodes[u], pv = graphNodes[v];
      if (!pu || !pv) return;
      ctx.beginPath();
      ctx.moveTo(pu.x, pu.y);
      ctx.lineTo(pv.x, pv.y);
      ctx.stroke();
    });
    ctx.restore();

    // Đánh dấu 2 nút cua / ngã ba (Ngã ba giữa & Góc cua trái)
    ["J_MID", "J_LEFT"].forEach(jid => {
      const jn = graphNodes[jid];
      if (!jn) return;
      ctx.save();
      ctx.fillStyle = "#ffffff";
      ctx.strokeStyle = "#334155";
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.arc(jn.x, jn.y, 11, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      ctx.font = "700 12px Inter, sans-serif";
      ctx.fillStyle = "#475569";
      ctx.fillText(jn.label || jid, jn.x, jn.y - 26);
      ctx.restore();
    });

    // 3. 3 Trạm điểm (1 Điểm chính + 2 Điểm phụ)
    MALL_PLACES.forEach(p => {
      const catMatch = state.mapCategory === "all" || p.category === state.mapCategory;
      const isSelected = state.selectedPlaceId === p.id;

      ctx.save();
      ctx.globalAlpha = catMatch ? 1 : 0.32;
      ctx.fillStyle = p.fill;
      ctx.strokeStyle = isSelected ? "#1a73e8" : "#dce3ec";
      ctx.lineWidth = isSelected ? 3 : 1.4;
      ctx.beginPath();
      ctx.roundRect(p.x, p.y, p.w, p.h, 16);
      ctx.fill();
      ctx.stroke();

      // Huy hiệu tròn POI + icon vector vẽ cân giữa hoàn hảo
      const pinX = p.labelX;
      const pinY = p.labelY - 20;
      ctx.fillStyle = p.color;
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.arc(pinX, pinY, 14, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      drawPoiGlyph(ctx, p.iconType, pinX, pinY);

      // Tên cửa hàng căn giữa chuẩn + viền trắng mềm
      ctx.font = "700 14px 'Plus Jakarta Sans', Inter, sans-serif";
      ctx.lineWidth = 4;
      ctx.strokeStyle = "rgba(255, 255, 255, 0.94)";
      ctx.strokeText(p.name, p.labelX, p.labelY + 10);
      ctx.fillStyle = "#1e293b";
      ctx.fillText(p.name, p.labelX, p.labelY + 10);

      ctx.font = "500 11.5px Inter, sans-serif";
      ctx.fillStyle = "#64748b";
      ctx.fillText(p.sub, p.labelX, p.labelY + 28);
      ctx.restore();
    });

    // 4. Các đảo ki-ốt nhỏ rải rác
    MALL_ISLANDS.forEach(k => {
      ctx.fillStyle = k.fill;
      ctx.strokeStyle = "#dce3ec";
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.roundRect(k.x, k.y, k.w, k.h, 10);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#64748b";
      ctx.font = "600 10.5px Inter, sans-serif";
      ctx.fillText(k.label, k.x + k.w / 2, k.y + k.h / 2);
    });

    // 5. 6 Bàn phục vụ Sảnh Trung Tâm
    DINING_TABLES.forEach(t => {
      ctx.fillStyle = "#ffffff";
      ctx.strokeStyle = "#d5dde8";
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      ctx.arc(t.x, t.y, 16, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#475569";
      ctx.font = "700 10px Inter, sans-serif";
      ctx.fillText(t.label, t.x, t.y);
    });

    // 6. Tuyến đường chỉ dẫn Google Maps (chỉ vẽ đoạn CÒN LẠI phía trước Bé Robi — không vòng ngược)
    const nodes = getActiveGraph().nodes || {};
    const isLiveNav = state.navPath && state.navPath.length > 1;
    const routeNodes = isLiveNav ? state.navPath : state.previewPath;
    if (routeNodes && routeNodes.length >= 1) {
      let graphPts = routeNodes.map(id => nodes[id]).filter(Boolean);
      const curPos = { x: state.renderPose.x, y: state.renderPose.y };

      // Cắt bỏ các điểm đã đi qua phía sau robot để tuyến xanh luôn thu ngắn mượt phía trước như Google Maps
      if (graphPts.length >= 2) {
        let bestSeg = 0;
        let bestDist = Infinity;
        for (let i = 0; i < graphPts.length - 1; i++) {
          const a = graphPts[i], b = graphPts[i + 1];
          const vx = b.x - a.x, vy = b.y - a.y;
          const len2 = vx * vx + vy * vy || 1;
          const t = Math.max(0, Math.min(1, ((curPos.x - a.x) * vx + (curPos.y - a.y) * vy) / len2));
          const px = a.x + t * vx, py = a.y + t * vy;
          const d = Math.hypot(curPos.x - px, curPos.y - py);
          if (d < bestDist) {
            bestDist = d;
            bestSeg = i;
          }
        }
        graphPts = graphPts.slice(bestSeg + 1);
      }

      const pts = orthogonalizePoints([curPos].concat(graphPts));
      if (pts.length > 1) {
        ctx.strokeStyle = "#1557b0";
        ctx.lineWidth = 10;
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        ctx.beginPath();
        pts.forEach((pt, i) => (i === 0 ? ctx.moveTo(pt.x, pt.y) : ctx.lineTo(pt.x, pt.y)));
        ctx.stroke();

        ctx.strokeStyle = "#4285f4";
        ctx.lineWidth = 6;
        ctx.beginPath();
        pts.forEach((pt, i) => (i === 0 ? ctx.moveTo(pt.x, pt.y) : ctx.lineTo(pt.x, pt.y)));
        ctx.stroke();

        ctx.save();
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 2.4;
        ctx.setLineDash([5, 16]);
        ctx.lineDashOffset = -(ts / 32);
        ctx.beginPath();
        pts.forEach((pt, i) => (i === 0 ? ctx.moveTo(pt.x, pt.y) : ctx.lineTo(pt.x, pt.y)));
        ctx.stroke();
        ctx.restore();

        // Ghim đỏ đích đến kiểu Google Maps
        const dest = pts[pts.length - 1];
        ctx.save();
        ctx.translate(dest.x, dest.y - 4);
        ctx.fillStyle = "#ea4335";
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.moveTo(0, 6);
        ctx.bezierCurveTo(-13, -8, -14, -24, 0, -24);
        ctx.bezierCurveTo(14, -24, 13, -8, 0, 6);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = "#ffffff";
        ctx.beginPath();
        ctx.arc(0, -14, 4.5, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }
    }

    // 7. Vật cản thử nghiệm / phát hiện
    (state.obstacles || []).forEach(obs => {
      ctx.fillStyle = "rgba(225, 29, 72, 0.16)";
      ctx.strokeStyle = "#e11d48";
      ctx.lineWidth = 2.2;
      ctx.beginPath();
      ctx.arc(obs.x, obs.y, obs.r || 18, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    });

    // 8. Bé Robi — Chấm xanh Google Maps Blue Dot + Chùm hướng nhìn realtime
    const rx = state.renderPose.x;
    const ry = state.renderPose.y;
    const rad = (state.renderPose.heading * Math.PI) / 180;
    const obsDist = Number(state.robot.obstacle_cm ?? 45);
    const coneColor = obsDist < 20 ? "rgba(225, 29, 72, 0.25)" : obsDist < 36 ? "rgba(217, 119, 6, 0.22)" : "rgba(26, 115, 232, 0.20)";

    ctx.save();
    ctx.translate(rx, ry);
    ctx.rotate(rad);

    ctx.fillStyle = coneColor;
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.arc(0, 0, 56, -Math.PI * 0.72, -Math.PI * 0.28);
    ctx.closePath();
    ctx.fill();

    const pulse = 21 + Math.sin(ts / 320) * 4.5;
    ctx.fillStyle = "rgba(26, 115, 232, 0.16)";
    ctx.beginPath();
    ctx.arc(0, 0, pulse, 0, Math.PI * 2);
    ctx.fill();

    ctx.fillStyle = "#1a73e8";
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.arc(0, 0, 14, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = "#ffffff";
    ctx.beginPath();
    ctx.moveTo(0, -6.5);
    ctx.lineTo(5, 4.5);
    ctx.lineTo(0, 2);
    ctx.lineTo(-5, 4.5);
    ctx.closePath();
    ctx.fill();
    ctx.restore();

    ctx.font = "800 13px 'Plus Jakarta Sans', Inter, sans-serif";
    ctx.lineWidth = 4;
    ctx.strokeStyle = "#ffffff";
    ctx.strokeText("Bé Robi", rx, ry + 28);
    ctx.fillStyle = "#1a73e8";
    ctx.fillText("Bé Robi", rx, ry + 28);

    ctx.restore();
  }

  // --- VIEW 4: TRỢ LÝ AI ---
  function renderChatView(root) {
    root.innerHTML = `
      <div class="card chat-shell">
        <div class="card-header" style="margin-bottom:12px">
          <h2 class="card-title">${ICONS.spark}<span>Trợ lý thông minh Bé Robi</span></h2>
          <button type="button" class="btn btn-outline btn-sm" id="btn-toggle-voice">
            ${state.voiceEnabled ? ICONS.volume : ICONS.volumeOff}
            <span>${state.voiceEnabled ? "Đang bật giọng nói" : "Đang tắt giọng nói"}</span>
          </button>
        </div>

        <div class="chat-messages" id="chat-messages"></div>

        <div class="quick-prompts">
          ${[
            "Highlands Coffee ở đâu?",
            "Nhà vệ sinh nằm ở khu nào?",
            "Hướng dẫn nhận hàng bằng mã PIN",
            "Tình trạng pin của Bé Robi"
          ].map(q => `<button type="button" class="chip-btn" data-prompt="${escapeHtml(q)}">${escapeHtml(q)}</button>`).join("")}
        </div>

        <form class="chat-input-bar" id="chat-form">
          <input type="text" id="chat-input" placeholder="Nhập câu hỏi cho Bé Robi..." style="flex:1;padding:11px 14px;border-radius:10px;border:1px solid var(--border-strong);font-size:14.5px;outline:none" required>
          <button type="submit" class="btn btn-primary" id="btn-send-chat">${ICONS.send}<span>Gửi</span></button>
        </form>
      </div>
    `;

    renderChatMessages();

    document.getElementById("btn-toggle-voice").addEventListener("click", () => {
      state.voiceEnabled = !state.voiceEnabled;
      renderChatView(root);
    });

    root.querySelectorAll("[data-prompt]").forEach(btn => {
      btn.addEventListener("click", () => sendChatMessage(btn.dataset.prompt));
    });

    document.getElementById("chat-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const input = document.getElementById("chat-input");
      const msg = input.value.trim();
      if (!msg) return;
      input.value = "";
      sendChatMessage(msg);
    });
  }

  function renderChatMessages() {
    const box = document.getElementById("chat-messages");
    if (!box) return;
    box.innerHTML = state.chatHistory.map(m => `
      <div class="msg-row ${m.sender}">
        <div class="msg-bubble">${escapeHtml(m.text)}</div>
      </div>
    `).join("");
    box.scrollTop = box.scrollHeight;
  }

  async function sendChatMessage(text) {
    state.chatHistory.push({ sender: "user", text });
    renderChatMessages();
    try {
      const res = await apiRequest("/api/ai/chat", {
        method: "POST",
        body: JSON.stringify({ message: text, role: getRole() })
      });
      const reply = res.reply || "Dạ em Robi đã ghi nhận câu hỏi của quý khách ạ.";
      state.chatHistory.push({ sender: "bot", text: reply });
      renderChatMessages();
      if (state.voiceEnabled && "speechSynthesis" in window) {
        const utter = new SpeechSynthesisUtterance(reply);
        utter.lang = "vi-VN";
        window.speechSynthesis.cancel();
        window.speechSynthesis.speak(utter);
      }
    } catch (err) {
      state.chatHistory.push({ sender: "bot", text: err.message });
      renderChatMessages();
    }
  }

  // --- VIEW 5: ĐIỀU HÀNH (MANAGER & ADMIN) — CÓ MÀN HÌNH CAMERA CSI ---
  async function renderOperationsView(root) {
    if (state.camRafId) {
      cancelAnimationFrame(state.camRafId);
      state.camRafId = null;
    }

    const dlInit = Number(state.robot.ultrasonic_left_cm ?? state.robot.obstacle_cm ?? 45);
    const drInit = Number(state.robot.ultrasonic_right_cm ?? state.robot.obstacle_cm ?? 45);

    root.innerHTML = `
      <div class="stack-lg">
        <!-- HÀNG 1: 2 CẢM BIẾN HC-SR04 HAI BÊN + CAMERA CSI Ở GIỮA -->
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">${ICONS.camera}<span>Camera CSI (Giữa) & 2x HC-SR04 Trái / Phải</span></h2>
            <span class="badge badge-blue" id="ctrl-direction">${escapeHtml(state.robot.direction)}</span>
          </div>

          <div class="ops-cockpit-grid">
            <!-- HC-SR04 TRÁI -->
            <div class="ops-sonar-card">
              <div class="ops-sonar-title">HC-SR04 Trái</div>
              <div class="ops-sonar-val" id="ops-us-left-val">${dlInit.toFixed(0)} cm</div>
              <div class="ops-sonar-meter">
                <div class="ops-sonar-fill" id="ops-us-left-bar" style="width:${Math.max(6, Math.min(100, dlInit))}%"></div>
              </div>
              <span class="badge badge-teal" id="ops-us-left-status">${dlInit < 18 ? "Rất gần" : dlInit < 30 ? "Cảnh báo" : "Thoáng"}</span>
              <div class="ops-sonar-sub">90° Trái • GPIO 17/27</div>
            </div>

            <!-- CAMERA CSI Ở GIỮA -->
            <div class="cam-viewport ops-cockpit-cam">
              <img id="robot-cam-img" src="/api/camera/stream?t=${Date.now()}" alt="Camera CSI trực tiếp">
              <canvas id="robot-cam-canvas" width="960" height="540" class="hidden"></canvas>
              <div class="cam-top-bar">
                <span class="cam-pill"><span class="cam-rec-dot"></span><span id="cam-live-badge">Camera CSI • Trực tiếp</span></span>
              </div>
              <div class="cam-bottom-bar">
                <span class="cam-pill" id="cam-hud-loc">${escapeHtml(state.robot.current_location)}</span>
                <span class="cam-pill" id="cam-hud-dir">${escapeHtml(state.robot.direction)} • ${state.robot.speed}%</span>
              </div>
            </div>

            <!-- HC-SR04 PHẢI -->
            <div class="ops-sonar-card">
              <div class="ops-sonar-title">HC-SR04 Phải</div>
              <div class="ops-sonar-val" id="ops-us-right-val">${drInit.toFixed(0)} cm</div>
              <div class="ops-sonar-meter">
                <div class="ops-sonar-fill" id="ops-us-right-bar" style="width:${Math.max(6, Math.min(100, drInit))}%"></div>
              </div>
              <span class="badge badge-teal" id="ops-us-right-status">${drInit < 18 ? "Rất gần" : drInit < 30 ? "Cảnh báo" : "Thoáng"}</span>
              <div class="ops-sonar-sub">90° Phải • GPIO 23/24</div>
            </div>
          </div>
        </div>

        <!-- HÀNG 2: BÀN LÁI ĐIỀU KHIỂN & ĐẶT VỊ TRÍ BAN ĐẦU -->
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">${ICONS.gamepad}<span>Bàn lái điều khiển 4WD & Vị trí robot</span></h2>
          </div>

          <div class="grid-2" style="align-items:center">
            <div class="dpad-grid">
              <button type="button" class="dpad-btn" data-drive="turn_left">${ICONS.rotateLeft}<span>Xoay trái</span></button>
              <button type="button" class="dpad-btn" data-drive="forward">${ICONS.arrowUp}<span>Tiến (W)</span></button>
              <button type="button" class="dpad-btn" data-drive="turn_right">${ICONS.rotateRight}<span>Xoay phải</span></button>
              <button type="button" class="dpad-btn" data-drive="strafe_left">${ICONS.arrowLeft}<span>Rẽ trái</span></button>
              <button type="button" class="dpad-btn dpad-stop" data-drive="stop">${ICONS.stop}<span>Dừng</span></button>
              <button type="button" class="dpad-btn" data-drive="strafe_right">${ICONS.arrowRight}<span>Rẽ phải</span></button>
              <div></div>
              <button type="button" class="dpad-btn" data-drive="backward">${ICONS.arrowDown}<span>Lùi (S)</span></button>
              <div></div>
            </div>

            <div style="display:flex;flex-direction:column;gap:12px">
              <div class="field">
                <label for="speed-slider">Tốc độ động cơ: <strong id="speed-value">${state.robot.speed}%</strong></label>
                <input type="range" id="speed-slider" min="20" max="100" step="5" value="${state.robot.speed}">
              </div>
              <div style="display:flex;gap:8px;align-items:center;padding-top:8px;border-top:1px solid var(--border)">
                <select id="ops-init-station" style="flex:1;padding:8px 10px;border-radius:10px;border:1px solid var(--border);font-size:13px;background:#fff;color:var(--ink)">
                  <option value="Điểm chính">Đặt ban đầu: Điểm chính</option>
                  <option value="Điểm phụ 1">Đặt ban đầu: Điểm phụ 1</option>
                  <option value="Điểm phụ 2">Đặt ban đầu: Điểm phụ 2</option>
                </select>
                <button type="button" class="btn btn-soft btn-sm" id="btn-ops-set-init">${ICONS.pin}<span>Đặt vị trí</span></button>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap">
                <button type="button" class="btn btn-danger btn-sm btn-full" id="btn-ctrl-estop">Dừng khẩn cấp toàn bộ động cơ</button>
              </div>
              <div class="muted-text" style="font-size:12.5px">
                Vị trí: <strong id="ctrl-location">${escapeHtml(state.robot.current_location)}</strong> •
                Siêu âm: <strong id="ctrl-obstacle">${escapeHtml(state.robot.obstacle_status)}</strong>
              </div>
            </div>
          </div>
        </div>
      </div>
    `;

    // Luồng Camera CSI thật (/api/camera/stream); nếu chạy trên PC không có cam mới tự fallback sang mô phỏng canvas
    const camImg = document.getElementById("robot-cam-img");
    const camCanvas = document.getElementById("robot-cam-canvas");
    if (camImg && camCanvas) {
      camImg.addEventListener("error", () => {
        camImg.classList.add("hidden");
        camCanvas.classList.remove("hidden");
        const badge = document.getElementById("cam-live-badge");
        if (badge) badge.textContent = "Camera mô phỏng (chưa gắn cam)";
        startCameraFeedLoop();
      });
    }

    // Đặt vị trí ban đầu của robot ngay trên trang Điều hành
    const btnOpsInit = document.getElementById("btn-ops-set-init");
    const selOpsInit = document.getElementById("ops-init-station");
    if (btnOpsInit && selOpsInit) {
      if (state.user && state.user.station && STORE_OPTIONS.includes(state.user.station)) {
        selOpsInit.value = state.user.station;
      }
      btnOpsInit.addEventListener("click", async () => {
        const station = selOpsInit.value;
        try {
          const res = await apiRequest("/api/nav/set_position", {
            method: "POST",
            body: JSON.stringify({ station })
          });
          state.navPath = [];
          if (typeof res.map_x === "number") state.robot.map_x = state.renderPose.x = res.map_x;
          if (typeof res.map_y === "number") state.robot.map_y = state.renderPose.y = res.map_y;
          if (typeof res.heading === "number") state.robot.heading = state.renderPose.heading = res.heading;
          showToast(res.message || `Đã đặt vị trí ban đầu tại ${station}.`, "success");
          refreshTelemetry();
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    }

    // Gắn sự kiện điều khiển động cơ
    root.querySelectorAll("[data-drive]").forEach(btn => {
      const action = btn.dataset.drive;
      btn.addEventListener("pointerdown", () => {
        btn.classList.add("active-press");
        sendDriveCommand(action);
      });
      const release = () => {
        if (!btn.classList.contains("active-press")) return;
        btn.classList.remove("active-press");
        if (action !== "stop") sendDriveCommand("stop");
      };
      btn.addEventListener("pointerup", release);
      btn.addEventListener("pointerleave", release);
    });

    const slider = document.getElementById("speed-slider");
    slider.addEventListener("input", () => {
      state.robot.speed = Number(slider.value);
      document.getElementById("speed-value").textContent = `${state.robot.speed}%`;
    });

    document.getElementById("btn-ctrl-estop").addEventListener("click", triggerEmergencyStop);
  }

  function startCameraFeedLoop() {
    const drawCam = (ts) => {
      if (state.route !== "/dieu-hanh") {
        state.camRafId = null;
        return;
      }
      const canvas = document.getElementById("robot-cam-canvas");
      if (!canvas) return;
      const ctx = canvas.getContext("2d");
      const W = canvas.width;
      const H = canvas.height;

      // Nền mô phỏng góc nhìn hành lang TTTM từ Camera CSI OV5647
      const bgGrad = ctx.createLinearGradient(0, 0, 0, H);
      bgGrad.addColorStop(0, "#101b33");
      bgGrad.addColorStop(0.52, "#1c2c4a");
      bgGrad.addColorStop(1, "#0d1629");
      ctx.fillStyle = bgGrad;
      ctx.fillRect(0, 0, W, H);

      // Lưới phối cảnh sàn hành lang 3D phía trước robot
      const moveOffset = (state.robot.direction && state.robot.direction !== "Đứng yên") ? ((ts / 14) % 48) : 0;
      ctx.strokeStyle = "rgba(125, 211, 252, 0.16)";
      ctx.lineWidth = 1.5;
      const vpX = W / 2;
      const vpY = H * 0.44;
      for (let i = -6; i <= 6; i++) {
        ctx.beginPath();
        ctx.moveTo(vpX + i * 28, vpY);
        ctx.lineTo(vpX + i * 155, H);
        ctx.stroke();
      }
      for (let r = 0; r < 7; r++) {
        const y = vpY + Math.pow((r * 48 + moveOffset) / 336, 1.65) * (H - vpY);
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(W, y);
        ctx.stroke();
      }

      // Vạch bám line trung tâm (TCRT5000 3 kênh)
      ctx.strokeStyle = "rgba(56, 189, 248, 0.55)";
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(vpX, vpY + 8);
      ctx.lineTo(vpX, H);
      ctx.stroke();

      // Lớp phủ nhận diện thị giác OpenCV & khoảng cách siêu âm
      if (state.camOverlayEnabled) {
        const dist = Number(state.robot.obstacle_cm ?? 45);
        const safeColor = dist < 20 ? "#f43f5e" : dist < 36 ? "#f59e0b" : "#10b981";

        // Vạch dẫn hướng khoảng cách an toàn phía trước bánh xe
        ctx.strokeStyle = safeColor;
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(W * 0.28, H * 0.92);
        ctx.lineTo(W * 0.38, H * 0.62);
        ctx.lineTo(W * 0.62, H * 0.62);
        ctx.lineTo(W * 0.72, H * 0.92);
        ctx.stroke();

        // Tâm ngắm nhẹ ở giữa khung hình
        ctx.strokeStyle = "rgba(255, 255, 255, 0.45)";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(vpX - 16, vpY); ctx.lineTo(vpX + 16, vpY);
        ctx.moveTo(vpX, vpY - 16); ctx.lineTo(vpX, vpY + 16);
        ctx.stroke();

        // Cảnh báo vật cản nếu lại gần
        if (dist < 36) {
          ctx.strokeStyle = safeColor;
          ctx.lineWidth = 2.5;
          ctx.strokeRect(vpX - 95, vpY - 40, 190, 110);
          ctx.fillStyle = safeColor;
          ctx.font = "700 15px Inter, sans-serif";
          ctx.textAlign = "center";
          ctx.fillText(`Vật cản phía trước: ${dist.toFixed(0)} cm`, vpX, vpY - 52);
        }
      }

      // Cập nhật chữ HUD overlay
      const dEl = document.getElementById("cam-hud-dist");
      const lEl = document.getElementById("cam-hud-loc");
      const dirEl = document.getElementById("cam-hud-dir");
      if (dEl) dEl.textContent = `Siêu âm: ${Number(state.robot.obstacle_cm ?? 45).toFixed(0)} cm`;
      if (lEl) lEl.textContent = state.robot.current_location || "Sảnh Trung Tâm";
      if (dirEl) dirEl.textContent = `${state.robot.direction || "Đứng yên"} • ${state.robot.speed}%`;

      state.camRafId = requestAnimationFrame(drawCam);
    };
    state.camRafId = requestAnimationFrame(drawCam);
  }

  async function sendDriveCommand(action) {
    try {
      await apiRequest("/api/control", {
        method: "POST",
        body: JSON.stringify({ action, speed: state.robot.speed })
      });
      refreshTelemetry();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function triggerEmergencyStop() {
    try {
      const res = await apiRequest("/api/motor/emergency", { method: "POST", body: JSON.stringify({}) });
      showToast(res.message || "Đã kích hoạt dừng khẩn cấp toàn bộ động cơ!", "warning");
      refreshTelemetry();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function loadMissionsTable() {
    const tbody = document.getElementById("missions-tbody");
    if (!tbody) return;
    try {
      const data = await apiRequest("/api/missions", { method: "GET" });
      state.missions = data.missions || [];
      if (!state.missions.length) {
        tbody.innerHTML = `<tr><td colspan="6" class="muted-text">Chưa có đơn giao hàng nào.</td></tr>`;
        return;
      }
      tbody.innerHTML = state.missions.map(m => {
        const st = MISSION_STATUS_VI[m.status] || { label: "Đang xử lý", cls: "badge-gray" };
        return `
          <tr>
            <td><strong>${escapeHtml(m.id)}</strong></td>
            <td>${escapeHtml(m.store)}</td>
            <td>${escapeHtml(m.item)}</td>
            <td>${escapeHtml(m.destination)}</td>
            <td><strong>${escapeHtml(m.otp || "—")}</strong></td>
            <td><span class="badge ${st.cls}">${st.label}</span></td>
          </tr>
        `;
      }).join("");
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="6" class="muted-text">${escapeHtml(err.message)}</td></tr>`;
    }
  }

  // --- VIEW 6: CÀI ĐẶT & HỆ THỐNG (ADMIN) ---
  async function renderSettingsView(root) {
    root.innerHTML = `
      <div class="card">
        <div class="tab-bar">
          <button type="button" class="tab-btn ${state.settingsTab === "users" ? "active" : ""}" data-tab="users">${ICONS.users}<span>Tài khoản & Phân quyền</span></button>
          <button type="button" class="tab-btn ${state.settingsTab === "ai" ? "active" : ""}" data-tab="ai">${ICONS.spark}<span>Cấu hình Trợ lý AI</span></button>
          <button type="button" class="tab-btn ${state.settingsTab === "gpio" ? "active" : ""}" data-tab="gpio">${ICONS.cpu}<span>Phần cứng & 40 chân GPIO</span></button>
          <button type="button" class="tab-btn ${state.settingsTab === "logs" ? "active" : ""}" data-tab="logs">${ICONS.list}<span>Nhật ký hệ thống</span></button>
        </div>
        <div id="settings-tab-body"></div>
      </div>
    `;

    root.querySelectorAll("[data-tab]").forEach(btn => {
      btn.addEventListener("click", () => {
        state.settingsTab = btn.dataset.tab;
        renderSettingsView(root);
      });
    });

    const body = document.getElementById("settings-tab-body");
    if (state.settingsTab === "users") await renderUsersTab(body);
    else if (state.settingsTab === "ai") await renderAiConfigTab(body);
    else if (state.settingsTab === "gpio") await renderGpioTab(body);
    else await renderLogsTab(body);
  }

  async function renderUsersTab(container) {
    container.innerHTML = `
      <div class="grid-main-side">
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Họ và tên</th>
                <th>Tài khoản</th>
                <th>Vai trò</th>
                <th>Trạng thái</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody id="users-tbody">
              <tr><td colspan="5" class="muted-text">Đang tải danh sách tài khoản...</td></tr>
            </tbody>
          </table>
        </div>

        <div class="card" style="background:var(--surface-alt);box-shadow:none">
          <h3 style="margin:0 0 12px;font-family:var(--font-display);font-size:15.5px">Thêm tài khoản nhân viên</h3>
          <div id="user-form-alert" class="alert-box hidden"></div>
          <form id="create-user-form" class="form-stack">
            <div class="field">
              <label for="u-fullname">Họ và tên</label>
              <input type="text" id="u-fullname" placeholder="Ví dụ: Trần Văn An" required>
            </div>
            <div class="field">
              <label for="u-username">Tên đăng nhập</label>
              <input type="text" id="u-username" placeholder="Ví dụ: nhanvien01" required>
            </div>
            <div class="field">
              <label for="u-password">Mật khẩu</label>
              <input type="password" id="u-password" placeholder="Nhập mật khẩu" required>
            </div>
            <div class="field">
              <label for="u-role">Vai trò phân quyền</label>
              <select id="u-role">
                <option value="manager">Điều phối viên (Điều khiển & Đơn hàng)</option>
                <option value="admin">Quản trị viên (Toàn quyền hệ thống)</option>
              </select>
            </div>
            <button type="submit" class="btn btn-primary btn-full">${ICONS.plus}<span>Tạo tài khoản</span></button>
          </form>
        </div>
      </div>
    `;

    const loadUsers = async () => {
      const tbody = document.getElementById("users-tbody");
      try {
        const res = await apiRequest("/api/users", { method: "GET" });
        const list = res.users || [];
        tbody.innerHTML = list.map(u => `
          <tr>
            <td><strong>${escapeHtml(u.fullName)}</strong></td>
            <td>${escapeHtml(u.username)}</td>
            <td><span class="badge ${u.role === "admin" ? "badge-blue" : "badge-teal"}">${ROLE_LABELS[u.role] || u.role}</span></td>
            <td><span class="badge ${u.isActive !== false ? "badge-teal" : "badge-red"}">${u.isActive !== false ? "Đang hoạt động" : "Đã khóa"}</span></td>
            <td>
              ${u.role === "admin"
                ? `<span class="muted-text" style="font-size:12.5px">Mặc định</span>`
                : `<button type="button" class="btn btn-outline btn-sm" data-toggle-uid="${escapeHtml(u.id)}">${u.isActive !== false ? "Tạm khóa" : "Mở khóa"}</button>`}
            </td>
          </tr>
        `).join("");

        tbody.querySelectorAll("[data-toggle-uid]").forEach(btn => {
          btn.addEventListener("click", async () => {
            try {
              await apiRequest("/api/users/toggle", {
                method: "POST",
                body: JSON.stringify({ userId: btn.dataset.toggleUid })
              });
              showToast("Đã cập nhật trạng thái tài khoản.", "success");
              loadUsers();
            } catch (err) {
              showToast(err.message, "error");
            }
          });
        });
      } catch (err) {
        tbody.innerHTML = `<tr><td colspan="5" class="muted-text">${escapeHtml(err.message)}</td></tr>`;
      }
    };

    document.getElementById("create-user-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const alertEl = document.getElementById("user-form-alert");
      try {
        const res = await apiRequest("/api/users/create", {
          method: "POST",
          body: JSON.stringify({
            fullName: document.getElementById("u-fullname").value.trim(),
            username: document.getElementById("u-username").value.trim(),
            password: document.getElementById("u-password").value.trim(),
            role: document.getElementById("u-role").value
          })
        });
        e.target.reset();
        showInlineAlert(alertEl, res.message || "Đã tạo tài khoản thành công.", "success");
        loadUsers();
      } catch (err) {
        showInlineAlert(alertEl, err.message, "error");
      }
    });

    await loadUsers();
  }

  async function renderAiConfigTab(container) {
    let cfg = { provider: "local", model: "gemini-1.5-flash", apiKey: "" };
    try {
      cfg = Object.assign(cfg, await apiRequest("/api/ai/config", { method: "GET" }));
    } catch (_) {}

    container.innerHTML = `
      <div style="max-width:560px">
        <div id="ai-cfg-alert" class="alert-box hidden"></div>
        <form id="ai-config-form" class="form-stack">
          <div class="field">
            <label for="ai-provider">Chế độ xử lý Trợ lý AI</label>
            <select id="ai-provider">
              <option value="local" ${cfg.provider === "local" ? "selected" : ""}>Xử lý nội bộ trên Raspberry Pi 4 (Không cần Internet)</option>
              <option value="gemini" ${cfg.provider === "gemini" ? "selected" : ""}>Google Gemini Cloud</option>
              <option value="openai" ${cfg.provider === "openai" ? "selected" : ""}>OpenAI Cloud</option>
            </select>
          </div>
          <div class="field">
            <label for="ai-model">Tên mô hình ngôn ngữ</label>
            <input type="text" id="ai-model" value="${escapeHtml(cfg.model || "gemini-1.5-flash")}" placeholder="Ví dụ: gemini-1.5-flash">
          </div>
          <div class="field">
            <label for="ai-key">Khóa kết nối dịch vụ (API Key)</label>
            <input type="password" id="ai-key" value="${escapeHtml(cfg.apiKey || "")}" placeholder="Để trống nếu dùng chế độ nội bộ">
          </div>
          <button type="submit" class="btn btn-primary">Lưu cấu hình AI</button>
        </form>
      </div>
    `;

    document.getElementById("ai-config-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const alertEl = document.getElementById("ai-cfg-alert");
      try {
        const res = await apiRequest("/api/ai/config", {
          method: "POST",
          body: JSON.stringify({
            provider: document.getElementById("ai-provider").value,
            model: document.getElementById("ai-model").value.trim(),
            apiKey: document.getElementById("ai-key").value.trim()
          })
        });
        showInlineAlert(alertEl, res.message || "Đã lưu cấu hình AI thành công.", "success");
        showToast("Đã lưu thiết lập Trợ lý AI.", "success");
      } catch (err) {
        showInlineAlert(alertEl, err.message, "error");
      }
    });
  }

  async function renderGpioTab(container) {
    container.innerHTML = `<p class="muted-text">Đang tải thông số bo mạch Carrier Board...</p>`;
    try {
      const hw = await apiRequest("/api/hardware/pinout", { method: "GET" });
      const rows = (hw.pinout || []).map(p => `
        <tr>
          <td><strong>Chân ${escapeHtml(p.pin ?? p.physical_pin ?? "")}</strong></td>
          <td>${escapeHtml(p.gpio ?? p.bcm ?? "—")}</td>
          <td>${escapeHtml(p.signal ?? p.function ?? p.net ?? "")}</td>
          <td>${escapeHtml(p.device ?? p.module ?? p.note ?? "")}</td>
        </tr>
      `).join("");

      container.innerHTML = `
        <div class="stack-md">
          <div class="alert-box alert-info">
            ${ICONS.cpu}
            <span><strong>Raspberry Pi 4 Model B (4GB)</strong> • Bo mạch: ${escapeHtml(hw.board || "Carrier Board 2 lớp 58.5 × 36.85 mm")} • Lớp đồng: F.Cu / B.Cu</span>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr><th>Chân vật lý</th><th>GPIO</th><th>Tín hiệu</th><th>Thiết bị kết nối</th></tr>
              </thead>
              <tbody>${rows || `<tr><td colspan="4" class="muted-text">Chưa có dữ liệu bảng chân GPIO.</td></tr>`}</tbody>
            </table>
          </div>
        </div>
      `;
    } catch (err) {
      container.innerHTML = `<div class="alert-box alert-error">${ICONS.alert}<span>${escapeHtml(err.message)}</span></div>`;
    }
  }

  async function renderLogsTab(container) {
    container.innerHTML = `<p class="muted-text">Đang tải nhật ký hoạt động...</p>`;
    try {
      const res = await apiRequest("/api/logs", { method: "GET" });
      const logs = res.logs || [];
      const rows = logs.map(l => {
        const cls = l.level === "SUCCESS" ? "badge-teal" : l.level === "WARNING" ? "badge-amber" : "badge-blue";
        return `
          <tr>
            <td>${escapeHtml(l.time)}</td>
            <td><span class="badge ${cls}">${escapeHtml(l.category)}</span></td>
            <td>${escapeHtml(l.message)}</td>
          </tr>
        `;
      }).join("");
      container.innerHTML = `
        <div class="table-wrap">
          <table>
            <thead><tr><th>Thời gian</th><th>Phân mục</th><th>Nội dung sự kiện</th></tr></thead>
            <tbody>${rows || `<tr><td colspan="3" class="muted-text">Chưa có sự kiện nào được ghi nhận.</td></tr>`}</tbody>
          </table>
        </div>
      `;
    } catch (err) {
      container.innerHTML = `<div class="alert-box alert-error">${ICONS.alert}<span>${escapeHtml(err.message)}</span></div>`;
    }
  }

  // ----------------------------------------------------------
  // 8. ĐĂNG NHẬP & ĐĂNG XUẤT
  // ----------------------------------------------------------
  function openLoginModal() {
    document.getElementById("login-error").classList.add("hidden");
    document.getElementById("login-modal").classList.remove("hidden");
    setTimeout(() => document.getElementById("login-username").focus(), 50);
  }

  function closeLoginModal() {
    document.getElementById("login-modal").classList.add("hidden");
  }

  async function handleLoginSubmit(e) {
    e.preventDefault();
    const errBox = document.getElementById("login-error");
    const username = document.getElementById("login-username").value.trim();
    const password = document.getElementById("login-password").value.trim();
    if (!username || !password) {
      showInlineAlert(errBox, "Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu.", "error");
      return;
    }

    try {
      const res = await apiRequest("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password })
      });
      state.token = res.token || "";
      state.user = res.user || null;
      localStorage.setItem("robi_token", state.token);
      closeLoginModal();
      e.target.reset();
      updateAuthUI();
      showToast(res.message || "Đăng nhập thành công!", "success");
      renderCurrentView();
    } catch (err) {
      showInlineAlert(errBox, err.message, "error");
    }
  }

  async function handleLogout() {
    try {
      await apiRequest("/api/auth/logout", {
        method: "POST",
        body: JSON.stringify({ token: state.token })
      });
    } catch (_) {}
    state.token = "";
    state.user = null;
    localStorage.removeItem("robi_token");
    updateAuthUI();
    showToast("Bạn đã đăng xuất khỏi hệ thống.", "info");
    if (state.route === "/home" || state.route === "/don-hang" || state.route === "/dieu-hanh" || state.route === "/cai-dat") {
      navigate("/map");
    } else {
      renderCurrentView();
    }
  }

  // ----------------------------------------------------------
  // 9. PHÍM TẮT BÀN PHÍM (OTP + LÁI XE MECANUM)
  // ----------------------------------------------------------
  const KEY_DRIVE_MAP = {
    w: "forward",
    s: "backward",
    a: "turn_left",
    d: "turn_right",
    q: "strafe_left",
    e: "strafe_right"
  };

  window.addEventListener("keydown", (e) => {
    if (e.target && ["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName)) return;

    // Lái xe bằng bàn phím ở trang Điều hành (chỉ Staff)
    if (state.route === "/dieu-hanh" && isStaff() && !e.repeat) {
      const k = e.key.toLowerCase();
      if (KEY_DRIVE_MAP[k]) {
        e.preventDefault();
        sendDriveCommand(KEY_DRIVE_MAP[k]);
      } else if (e.code === "Space") {
        e.preventDefault();
        sendDriveCommand("stop");
      }
    }
  });

  window.addEventListener("keyup", (e) => {
    if (state.route === "/dieu-hanh" && isStaff()) {
      const k = e.key.toLowerCase();
      if (KEY_DRIVE_MAP[k]) {
        sendDriveCommand("stop");
      }
    }
  });

  // ----------------------------------------------------------
  // 10. KHỞI TẠO ỨNG DỤNG
  // ----------------------------------------------------------
  async function init() {
    document.getElementById("btn-open-login").addEventListener("click", openLoginModal);
    document.getElementById("btn-close-login").addEventListener("click", closeLoginModal);
    document.getElementById("btn-logout").addEventListener("click", handleLogout);
    document.getElementById("btn-top-estop").addEventListener("click", triggerEmergencyStop);
    document.getElementById("login-form").addEventListener("submit", handleLoginSubmit);

    document.getElementById("btn-mobile-auth").addEventListener("click", () => {
      if (state.user) handleLogout();
      else openLoginModal();
    });

    document.getElementById("login-modal").addEventListener("click", (e) => {
      if (e.target.id === "login-modal") closeLoginModal();
    });

    document.querySelectorAll("[data-quick-user]").forEach(btn => {
      btn.addEventListener("click", () => {
        document.getElementById("login-username").value = btn.dataset.quickUser;
        document.getElementById("login-password").value = btn.dataset.quickPass;
      });
    });

    window.addEventListener("popstate", () => {
      navigate(window.location.pathname, false);
    });

    // Khôi phục phiên đăng nhập nếu có token
    if (state.token) {
      try {
        const me = await apiRequest("/api/auth/me", { method: "GET" });
        if (me.authenticated && me.user) {
          state.user = me.user;
        } else {
          state.token = "";
          localStorage.removeItem("robi_token");
        }
      } catch (_) {
        state.token = "";
        localStorage.removeItem("robi_token");
      }
    }

    updateAuthUI();
    navigate(window.location.pathname, false);
    refreshTelemetry();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
