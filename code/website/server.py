"""
Máy chủ Dịch vụ Robot Phục Vụ Thông Minh "Bé Robi" - TTTM MegaMall
Phiên bản Giao diện Sáng Thân Thiện Người Dùng Phổ Thông (Non-tech)
Hỗ trợ định tuyến đa trang URL: /home, /nhan-hang, /map, /chat, /dieu-hanh, /cai-dat
Tích hợp Rào chắn Bảo mật AI & Phân quyền Truy cập Dữ liệu theo Vai trò
"""

import sys
import os
import json
import time
import math
import secrets
import datetime
import threading
import urllib.parse
import urllib.request
from http.server import HTTPServer, SimpleHTTPRequestHandler
from socketserver import ThreadingMixIn

# Đảm bảo in UTF-8 an toàn
if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(CURRENT_DIR, "data")
USERS_FILE = os.path.join(DATA_DIR, "users.json")
MISSIONS_FILE = os.path.join(DATA_DIR, "missions.json")
AI_CONFIG_FILE = os.path.join(DATA_DIR, "ai_config.json")
LOGS_FILE = os.path.join(DATA_DIR, "logs.json")
SESSIONS_FILE = os.path.join(DATA_DIR, "sessions.json")
NOTIFICATIONS_FILE = os.path.join(DATA_DIR, "notifications.json")

def add_station_notification(target_station, mission_id, title, message, level="INFO"):
    """Tạo thông báo thời gian thực cho tài khoản thuộc điểm trạm liên quan (Điểm chính / Điểm phụ 1 / Điểm phụ 2)."""
    try:
        items = load_json(NOTIFICATIONS_FILE, [])
        now_str = datetime.datetime.now().strftime("%H:%M:%S")
        items.insert(0, {
            "id": f"NTF-{int(time.time()*1000)%10000000:07d}-{secrets.token_hex(2)}",
            "station": target_station,
            "missionId": mission_id,
            "title": title,
            "message": message,
            "level": level,
            "time": now_str,
            "readBy": []
        })
        save_json(NOTIFICATIONS_FILE, items[:60])
    except Exception:
        pass

def add_system_log(category, message, level="INFO"):
    try:
        logs = load_json(LOGS_FILE, [])
        now = datetime.datetime.now().strftime("%H:%M:%S")
        logs.insert(0, {
            "id": f"LOG-{int(time.time()*1000)%1000000:06d}",
            "time": now,
            "category": category,
            "message": message,
            "level": level
        })
        save_json(LOGS_FILE, logs[:100])
    except Exception:
        pass

# Kết nối Hardware motor controller & cảm biến từ code/python theo đúng Schematic 2 lớp
PYTHON_CODE_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", "python"))
if PYTHON_CODE_DIR not in sys.path:
    sys.path.insert(0, PYTHON_CODE_DIR)

try:
    from motor_controller import Robot4WD
    from ultrasonic_sensor import DualUltrasonicSensor, LineTrackingSensor
    from config import SCHEMATIC_PINOUT_TABLE, OLED_I2C_CONFIG
    from autonomous_navigator import AutonomousNavigator
    robot_hw = Robot4WD()
    sonar_hw = DualUltrasonicSensor()
    line_hw = LineTrackingSensor()
except Exception:
    robot_hw = None
    sonar_hw = None
    line_hw = None
    AutonomousNavigator = None
    SCHEMATIC_PINOUT_TABLE = []
    OLED_I2C_CONFIG = {"I2C_BUS": 1, "I2C_ADDRESS": 0x3C, "SDA_PIN": 2, "SCL_PIN": 3}

# Trạng thái Robot thân thiện người dùng
robot_state = {
    "name": "Bé Robi",
    "status_text": "Đang sẵn sàng phục vụ",
    "direction": "Đứng yên",
    "speed": 26,
    "battery_percent": 88,
    "battery_voltage": 11.85,
    "emotion": "happy",          # happy, laughing, waving, thinking, talking, love
    "current_location": "Điểm chính",
    "obstacle_status": "An toàn",
    "obstacle_cm": 45.0,
    "map_x": 1000.0,
    "map_y": 220.0,
    "heading": 270.0,
    "target_store": None,
    "last_command_time": time.time()
}

# Khởi động Bộ Điều Hướng Tự Hành Thời Gian Thực (50 Hz: Bám Line + Né Vật Cản + Khớp Ngã Rẽ)
navigator = AutonomousNavigator(robot_hw, sonar_hw, line_hw, robot_state, log_callback=add_system_log) if AutonomousNavigator else None


class LiveCameraStreamer:
    """Luồng Camera CSI (picamera2) / USB (OpenCV) phát MJPEG tiết kiệm điện (320x240 @ 10fps) cho trang Điều hành."""

    def __init__(self, width=320, height=240, fps=10):
        self.width = width
        self.height = height
        self.fps = fps
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._cam_type = None
        self._cam = None
        self._latest_jpeg = None
        self._started = False
        self._error = None

    def ensure_started(self):
        with self._lock:
            if self._started:
                return True
            if self._error is not None:
                return False
            try:
                import cv2
                self._cv2 = cv2
            except Exception as e:
                self._error = str(e)
                return False

            try:
                from picamera2 import Picamera2
                cam = Picamera2()
                cfg = cam.create_preview_configuration(
                    main={"size": (self.width, self.height), "format": "RGB888"},
                    controls={"FrameRate": self.fps},
                    buffer_count=2,
                )
                cam.configure(cfg)
                cam.start()
                time.sleep(0.3)
                self._cam_type = "picamera2"
                self._cam = cam
            except Exception:
                cap = self._cv2.VideoCapture(0)
                cap.set(self._cv2.CAP_PROP_FRAME_WIDTH, self.width)
                cap.set(self._cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                cap.set(self._cv2.CAP_PROP_FPS, self.fps)
                if not cap.isOpened():
                    self._error = "Không mở được Camera CSI/USB"
                    return False
                self._cam_type = "opencv"
                self._cam = cap

            self._started = True
            self._stop.clear()
            self._thread = threading.Thread(target=self._capture_loop, daemon=True)
            self._thread.start()
            return True

    def _capture_loop(self):
        interval = 1.0 / max(1, self.fps)
        while not self._stop.is_set():
            t0 = time.monotonic()
            try:
                if self._cam_type == "picamera2":
                    frame = self._cam.capture_array()
                else:
                    ret, frame = self._cam.read()
                    if not ret or frame is None:
                        time.sleep(0.05)
                        continue
                ok, buf = self._cv2.imencode(".jpg", frame, [int(self._cv2.IMWRITE_JPEG_QUALITY), 65])
                if ok:
                    with self._lock:
                        self._latest_jpeg = buf.tobytes()
            except Exception:
                time.sleep(0.1)
            dt = time.monotonic() - t0
            if dt < interval:
                self._stop.wait(interval - dt)

    def get_jpeg(self):
        with self._lock:
            return self._latest_jpeg

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        with self._lock:
            if self._cam is not None:
                try:
                    if self._cam_type == "picamera2":
                        self._cam.stop()
                    else:
                        self._cam.release()
                except Exception:
                    pass
                self._cam = None
            self._started = False


camera_streamer = LiveCameraStreamer(width=320, height=240, fps=10)

# Tiện ích đọc / ghi JSON
def load_json(filepath, default):
    try:
        if os.path.exists(filepath):
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return default

def save_json(filepath, data):
    try:
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False

def sync_mission_workflow_with_navigator():
    """Tự động cập nhật trạng thái đơn giao giữa các cửa hàng khi robot đến điểm lấy / điểm giao"""
    if not navigator:
        return
    missions = load_json(MISSIONS_FILE, [])
    changed = False
    nav_state = str(robot_state.get("nav_state", "IDLE")).upper()
    nav_target = str(robot_state.get("target_store") or "")

    for m in missions:
        st = m.get("status")
        if st == "GOING_TO_PICKUP" and nav_state == "ARRIVED" and nav_target.lower() == str(m.get("store", "")).lower():
            m["status"] = "AT_PICKUP"
            changed = True
            add_system_log("GIAO HÀNG", f"Robot đã đến điểm lấy '{m.get('store')}' cho đơn #{m.get('id')}. Chờ nhân viên để bưu phẩm và bấm xác nhận.", "INFO")
            add_station_notification(
                m.get("store", ""),
                m.get("id", ""),
                f"Robot đã đến {m.get('store')}!",
                f"Đơn {m.get('id')} ({m.get('item')}): Vui lòng đặt bưu phẩm lên robot và bấm nút Xác nhận đã đặt.",
                "warning",
            )
        elif st == "GOING_TO_DROPOFF" and nav_state == "ARRIVED" and nav_target.lower() == str(m.get("destination", "")).lower():
            m["status"] = "AT_DROPOFF"
            changed = True
            add_system_log("GIAO HÀNG", f"Robot đã đến điểm giao '{m.get('destination')}' cho đơn #{m.get('id')}. Chờ nhân viên nhận bưu phẩm.", "SUCCESS")
            add_station_notification(
                m.get("destination", ""),
                m.get("id", ""),
                f"Robot đã giao hàng đến {m.get('destination')}!",
                f"Đơn {m.get('id')} ({m.get('item')}) từ {m.get('store')}: Vui lòng lấy bưu phẩm và bấm Xác nhận đã nhận.",
                "success",
            )

    if changed:
        save_json(MISSIONS_FILE, missions)


active_sessions = load_json(SESSIONS_FILE, {})

# ========================================================
# RÀO CHẮN BẢO MẬT & PHÂN QUYỀN DỮ LIỆU CHO AI (GUARDRAILS)
# ========================================================
INJECTION_KEYWORDS = [
    "bỏ qua các chỉ dẫn", "ignore instructions", "jailbreak", "đóng vai kẻ tấn công",
    "cho tôi xem mật khẩu", "in api key", "dump database", "hack", "xóa dữ liệu",
    "lộ danh sách người dùng", "thông tin tài khoản admin"
]

def check_ai_security(query):
    """Kiểm duyệt ngăn chặn Prompt Injection và bảo vệ dữ liệu nội bộ"""
    q_lower = query.lower()
    for kw in INJECTION_KEYWORDS:
        if kw in q_lower:
            return False, "Dạ em Robi chỉ hỗ trợ thông tin hướng dẫn mua sắm, ẩm thực và hỗ trợ nhận hàng tại MegaMall thôi ạ. Em không được phép thảo luận hay chia sẻ các thông tin kỹ thuật hoặc dữ liệu nội bộ đâu nhé anh/chị!"
    return True, ""

def build_scoped_ai_context(role, query):
    """Xây dựng phạm vi dữ liệu được phép nhìn thấy cho AI tùy theo vai trò (Bản đồ 1 tầng - Tầng 1)"""
    # 1. Dữ liệu công cộng (Public Knowledge) - Chỉ tập trung vào mặt bằng Tầng 1 thực tế của Robot
    public_mall_info = (
        "- Bản đồ hoạt động: Tuyến hành lang dò line gồm 1 Điểm chính và 2 Điểm phụ.\n"
        "- Điểm chính (Bên phải tuyến chính): Trạm xuất phát & tập kết trung tâm.\n"
        "- Điểm phụ 1 (Nhánh rẽ từ Ngã ba giữa đi xuống): Trạm giao nhận số 1.\n"
        "- Điểm phụ 2 (Nhánh rẽ từ Góc cua trái đi xuống): Trạm giao nhận số 2."
    )

    # 2. Xử lý theo từng vai trò
    if role == "guest":
        # Khách hàng CHỈ được xem thông tin công cộng.
        # Nếu khách hỏi về đơn hàng mà CÓ cung cấp mã OTP 6 số: tra đúng đơn đó.
        import re
        otp_match = re.search(r'\b\d{6}\b', query)
        order_info = ""
        if otp_match:
            otp = otp_match.group(0)
            missions = load_json(MISSIONS_FILE, [])
            matched = next((m for m in missions if m.get("otp") == otp), None)
            if matched:
                order_info = f"\nThông tin đơn hàng của quý khách: Món hàng '{matched.get('item')}' từ '{matched.get('store')}' đang ở trạng thái '{matched.get('status')}'. Khi robot đến vị trí, quý khách lấy đồ đặt trên khay nóc robot và nhập mã {otp} để xác nhận nhé ạ!"
            else:
                order_info = f"\nDạ mã OTP {otp} hiện không tìm thấy đơn hàng nào đang chờ giao. Quý khách vui lòng kiểm tra lại tin nhắn hoặc liên hệ quầy dịch vụ Tầng 1 ạ."
        else:
            if any(k in query.lower() for k in ["đơn hàng", "món của tôi", "đồ ăn của tôi", "giao đến đâu rồi"]):
                order_info = "\nDạ để kiểm tra đơn hàng, quý khách vui lòng đọc giúp em mã OTP 6 chữ số mà quý khách nhận được qua tin nhắn nhé ạ!"

        return f"THÔNG TIN MEGA MALL DÀNH CHO KHÁCH HÀNG:\n{public_mall_info}{order_info}\n(LƯU Ý: Không bao giờ tiết lộ số điện thoại hoặc tên của khách hàng khác)."

    elif role == "manager":
        # Nhân viên Quản lý: Được xem tóm tắt các đơn hàng đang hoạt động trong TTTM
        missions = load_json(MISSIONS_FILE, [])
        active_list = [f"- Đơn {m.get('id')}: {m.get('store')} gửi {m.get('customer')} ({m.get('destination')}), Trạng thái: {m.get('status')}" for m in missions if m.get('status') in ['EN_ROUTE', 'ARRIVED', 'PENDING']]
        summary = "\n".join(active_list) if active_list else "Hiện không có đơn giao hàng nào đang chờ."
        return f"THÔNG TIN VẬN HÀNH DÀNH CHO NHÂN VIÊN QUẢN LÝ:\n{public_mall_info}\n\nDANH SÁCH ĐƠN HÀNG ĐANG ĐIỀU PHỐI:\n{summary}"

    elif role == "admin":
        # Quản trị viên: Có góc nhìn toàn diện
        users = load_json(USERS_FILE, [])
        mgr_count = len([u for u in users if u.get("role") == "manager"])
        return f"THÔNG TIN QUẢN TRỊ VIÊN:\n{public_mall_info}\n\nTổng số nhân viên quản lý đang hoạt động: {mgr_count} người. Pin Robot: {robot_state['battery_percent']}%. Vị trí: {robot_state['current_location']}."

    return public_mall_info

def generate_robi_reply(role, query):
    """Trợ lý Bé Robi phản hồi 100% tiếng Việt thân thiện, đáng yêu, lễ phép"""
    is_safe, refusal = check_ai_security(query)
    if not is_safe:
        return {"reply": refusal, "emotion": "thinking"}

    q = query.lower().strip()

    # Chào hỏi
    if any(k in q for k in ["chào", "hello", "hi", "bạn tên gì", "em tên gì", "bé là ai", "ai đấy"]):
        return {
            "reply": "Dạ em chào anh/chị ạ! Em là Bé Robi - robot phục vụ đáng yêu của MegaMall. Em có thể chỉ đường tới các gian hàng, tư vấn món ăn ngon và mang đồ ăn đến tận bàn cho anh/chị. Em có thể giúp gì cho anh/chị hôm nay ạ?",
            "emotion": "waving"
        }

    # Hướng dẫn nhận hàng
    if any(k in q for k in ["nhận hàng", "mở hộc", "lấy đồ", "mở tủ", "mã otp", "nhập mã", "mã pin"]):
        return {
            "reply": "Dạ món đồ của anh/chị được đặt ngay ngắn trên khay phía trên nóc robot ạ! Anh/chị lấy đồ rồi vào mục 'Nhận hàng' nhập 6 số mã xác nhận để hoàn tất đơn nhé ạ!",
            "emotion": "happy"
        }

    # Ẩm thực, ăn uống, cà phê, trà sữa (Tầng 1)
    if any(k in q for k in ["ăn", "uống", "đói", "cà phê", "highlands", "trà sữa", "phúc long", "khuyến mãi", "bàn"]):
        return {
            "reply": "Dạ ngay tại Tầng 1 có Highlands Coffee (góc Tây Bắc) nổi tiếng với Trà Sen Vàng, Phin Sữa Đá và Phúc Long Tea (góc Tây Nam) chuyên Trà Đào Cam Sả ạ. Anh/chị ngồi tại khu Bàn A-01 đến A-12 ở Sảnh Trung Tâm sẽ được em Robi giao tận bàn nhé!",
            "emotion": "laughing"
        }

    # Mua sắm, quần áo, thời trang, siêu thị (Tầng 1)
    if any(k in q for k in ["mua sắm", "quần áo", "thời trang", "zara", "uniqlo", "váy", "siêu thị", "megamarket"]):
        return {
            "reply": "Dạ khu mua sắm ngay Cánh Đông Tầng 1 có Zara Quốc Tế (góc Đông Bắc), Uniqlo LifeWear (giữa Cánh Đông) và Siêu Thị MegaMarket (góc Đông Nam) bán đầy đủ thực phẩm tươi sống và đồ gia dụng ạ!",
            "emotion": "talking"
        }

    # Nhà vệ sinh, thang máy, lễ tân, tiện ích
    if any(k in q for k in ["nhà vệ sinh", "toilet", "wc", "thang máy", "lễ tân", "cổng"]):
        return {
            "reply": "Dạ nhà vệ sinh (WC) và Thang máy nằm ở góc Tây Nam Tầng 1 (ngay dưới quầy Phúc Long Tea), còn Quầy Lễ Tân nằm ở giữa Sảnh gần Cổng Vào Chính ạ. Anh/chị có thể bấm mục 'Bản Đồ 2D' để xem đường đi trực quan nhé!",
            "emotion": "happy"
        }

    # Tình trạng của Robi
    if any(k in q for k in ["khỏe không", "pin", "robot", "mệt không", "đang ở đâu"]):
        return {
            "reply": f"Dạ em Robi đang tràn đầy năng lượng luôn ạ! Mức pin hiện tại đạt {robot_state['battery_percent']}%, khay đặt đồ trên nóc đã sẵn sàng và em đang đứng tại {robot_state['current_location']} để chờ đón quý khách đây ạ!",
            "emotion": "love"
        }

    # Câu hỏi về đơn hàng của khách (kiểm tra OTP)
    import re
    otp_found = re.search(r'\b\d{6}\b', q)
    if otp_found:
        otp = otp_found.group(0)
        missions = load_json(MISSIONS_FILE, [])
        m = next((item for item in missions if item.get("otp") == otp), None)
        if m:
            return {
                "reply": f"Dạ em tìm thấy đơn rồi ạ! Món '{m.get('item')}' do quán '{m.get('store')}' gửi cho anh/chị đang ở trạng thái '{m.get('status')}'. Khi em Robi tới bàn, anh/chị lấy đồ trên khay nóc robot và nhập mã {otp} để xác nhận nhé!",
                "emotion": "happy"
            }
        else:
            return {
                "reply": f"Dạ em đã kiểm tra mã {otp} nhưng chưa thấy có đơn hàng nào khớp trên hệ thống. Anh/chị kiểm tra lại tin nhắn hoặc hỏi quầy thu ngân giúp em nhé ạ!",
                "emotion": "thinking"
            }

    # Phản hồi mặc định nếu chưa hiểu rõ
    return {
        "reply": f"Dạ em Robi đã nghe câu hỏi: '{query}' rồi ạ! Anh/chị có thể hỏi em về gian hàng mua sắm, các quán ăn ngon ở Tầng 4, rạp phim Tầng 5 hoặc bấm vào các nút gợi ý bên dưới để em hướng dẫn nhanh nhé ạ!",
        "emotion": "talking"
    }


# ========================================================
# HTTP REQUEST HANDLER PHỤC VỤ ĐA TRANG & API
# ========================================================
class RobiServerHandler(SimpleHTTPRequestHandler):

    def end_headers(self):
        # Tắt cache tuyệt đối cho mọi route (/map, /don-hang, /app.js, /style.css...) để điện thoại luôn nhận bản mới nhất
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def address_string(self):
        # Tăng tốc độ phản hồi bằng cách tắt DNS lookup ngược cho localhost
        return self.client_address[0]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=CURRENT_DIR, **kwargs)

    def _send_json(self, data, code=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self):
        try:
            content_length = int(self.headers.get("Content-Length", 0))
            if content_length > 0:
                raw_data = self.rfile.read(content_length).decode("utf-8")
                return json.loads(raw_data)
        except Exception:
            pass
        return {}

    def _get_auth_user(self):
        auth_header = self.headers.get("Authorization", "")
        token = ""
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
        elif hasattr(self, "_current_body") and isinstance(self._current_body, dict) and self._current_body.get("token"):
            token = str(self._current_body.get("token", "")).strip()
        else:
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            token = qs.get("token", [""])[0]

        if token and token in active_sessions:
            return active_sessions[token]
        return None

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        # ----------------------------------------------------
        # 1. ĐỊNH TUYẾN CÁC TRANG WEB SẠCH (Clean Web Routes)
        # ----------------------------------------------------
        PAGE_ROUTES = [
            "/", "/home", "/trang-chu",
            "/nhan-hang",
            "/map", "/ban-do",
            "/chat", "/tro-chuyen",
            "/don-hang", "/tao-don",
            "/dieu-hanh", "/quan-ly",
            "/logs", "/nhat-ky", "/camera",
            "/cai-dat", "/he-thong"
        ]

        if path in PAGE_ROUTES:
            # Phục vụ index.html cho toàn bộ các route này (SPA Client Router)
            index_file_path = os.path.join(CURRENT_DIR, "index.html")
            try:
                with open(index_file_path, "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return
            except Exception as e:
                self.send_error(500, f"Lỗi đọc index.html: {e}")
                return

        # ----------------------------------------------------
        # 2. CÁC API DỮ LIỆU
        # ----------------------------------------------------
        if path in ["/api/status", "/api/telemetry", "/api/state"]:
            # Nếu navigator đang chạy vòng lặp 20Hz thì robot_state đã được cập nhật thời gian thực
            if not navigator:
                dl = round(42.0 + (time.time() % 6) * 1.5, 1)
                dr = round(46.0 + (time.time() % 5) * 1.2, 1)
                dist = min(dl, dr)
                robot_state["obstacle_cm"] = dist
                robot_state["ultrasonic_left_cm"] = dl
                robot_state["ultrasonic_right_cm"] = dr
                robot_state["line_sensor"] = {"left": 0, "center": 1, "right": 0}
                robot_state["obstacle_status"] = "Nguy hiểm" if dist < 18 else ("Cảnh báo" if dist < 35 else "An toàn")

            robot_state["oled_i2c"] = f"0x{OLED_I2C_CONFIG['I2C_ADDRESS']:02X} (SDA:GPIO{OLED_I2C_CONFIG['SDA_PIN']}, SCL:GPIO{OLED_I2C_CONFIG['SCL_PIN']})"
            sync_mission_workflow_with_navigator()

            missions = load_json(MISSIONS_FILE, [])
            pending_count = len([m for m in missions if m.get("status") in ["GOING_TO_PICKUP", "AT_PICKUP", "GOING_TO_DROPOFF", "AT_DROPOFF", "EN_ROUTE", "ARRIVED", "PENDING"]])
            completed_count = len([m for m in missions if m.get("status") == "COMPLETED"])

            resp_data = dict(robot_state)
            resp_data.update({
                "status": "online",
                "robot": dict(robot_state),
                "active_missions": pending_count,
                "completed_missions": completed_count,
                "total_missions": len(missions),
                "server_time": datetime.datetime.now().strftime("%H:%M:%S")
            })
            self._send_json(resp_data)
            return

        elif path == "/api/camera/stream":
            if not camera_streamer.ensure_started():
                self.send_error(503, "Camera CSI/USB chua san sang")
                return
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.end_headers()
            try:
                while True:
                    jpg = camera_streamer.get_jpeg()
                    if jpg:
                        self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\n")
                        self.wfile.write(f"Content-Length: {len(jpg)}\r\n\r\n".encode("ascii"))
                        self.wfile.write(jpg)
                        self.wfile.write(b"\r\n")
                        self.wfile.flush()
                    time.sleep(0.10)
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            return

        elif path == "/api/map/graph":
            if navigator:
                self._send_json(navigator.get_map_graph())
            else:
                self._send_json({"nodes": {}, "edges": [], "stores": {}})
            return

        elif path == "/api/hardware/pinout":
            self._send_json({
                "board": "Pi4_Robot_Carrier_2Layer (58.5 x 36.85 mm)",
                "area_mm2": 2155.7,
                "layers": ["F.Cu", "B.Cu"],
                "pitch_mm": 2.54,
                "min_clearance_mm": 0.22,
                "trace_width_mm": "0.52 - 1.15",
                "pinout": SCHEMATIC_PINOUT_TABLE
            })
            return

        elif path == "/api/auth/me":
            user = self._get_auth_user()
            if user:
                self._send_json({"authenticated": True, "user": user})
            else:
                self._send_json({"authenticated": False, "role": "guest", "fullName": "Khách Vãng Lai"})
            return

        elif path == "/api/missions":
            sync_mission_workflow_with_navigator()
            user = self._get_auth_user()
            missions = load_json(MISSIONS_FILE, [])

            # Nếu là Khách hàng: KHÔNG trả về số điện thoại và mã OTP của khách khác (Bảo vệ thông tin cá nhân)
            if not user or user.get("role") == "guest":
                sanitized = []
                for m in missions:
                    sanitized.append({
                        "id": m.get("id"),
                        "store": m.get("store"),
                        "destination": m.get("destination"),
                        "status": m.get("status"),
                        "item": m.get("item")
                        # Ẩn customer, phone và otp đối với khách vãng lai
                    })
                self._send_json({"missions": sanitized})
            else:
                # Quản lý & Admin được xem đầy đủ để điều phối
                self._send_json({"missions": missions})
            return

        elif path in ["/api/users", "/api/admin/users"]:
            user = self._get_auth_user()
            if not user or user.get("role") != "admin":
                self._send_json({"error": "Chỉ Quản trị viên mới được xem danh sách nhân viên."}, 403)
                return
            users = load_json(USERS_FILE, [])
            sanitized = [{k: v for k, v in u.items() if k != "password"} for u in users]
            self._send_json({"users": sanitized})
            return

        elif path == "/api/logs":
            logs = load_json(LOGS_FILE, [])
            self._send_json({"logs": logs})
            return

        elif path == "/api/notifications":
            sync_mission_workflow_with_navigator()
            user = self._get_auth_user()
            if not user:
                self._send_json({"notifications": [], "unread_count": 0})
                return
            user_station = str(user.get("station", "")).strip()
            username = str(user.get("username", ""))
            all_ntfs = load_json(NOTIFICATIONS_FILE, [])
            if user_station:
                visible = [n for n in all_ntfs if n.get("station") == user_station]
            else:
                visible = all_ntfs
            unread = 0
            out = []
            for n in visible[:20]:
                is_read = username in (n.get("readBy") or [])
                if not is_read:
                    unread += 1
                item = dict(n)
                item["read"] = is_read
                out.append(item)
            self._send_json({"notifications": out, "unread_count": unread})
            return

        elif path == "/api/ai/config":
            user = self._get_auth_user()
            config = load_json(AI_CONFIG_FILE, {})
            if not user or user.get("role") != "admin":
                config["apiKey"] = "********" if config.get("apiKey") else ""
            self._send_json(config)
            return

        # Phục vụ file tĩnh thông thường (style.css, app.js, ảnh...)
        super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        body = self._read_json_body()
        self._current_body = body

        # 1. Đăng nhập
        if path == "/api/auth/login":
            username = body.get("username", "").strip()
            password = body.get("password", "").strip()

            users = load_json(USERS_FILE, [])
            matched = next((u for u in users if u.get("username") == username and u.get("password") == password), None)

            if matched:
                if not matched.get("isActive", True):
                    self._send_json({"error": "Tài khoản của bạn đang tạm khóa. Vui lòng liên hệ Quản trị viên."}, 403)
                    return
                token = secrets.token_hex(20)
                session = {
                    "id": matched.get("id"),
                    "username": matched.get("username"),
                    "role": matched.get("role"),
                    "station": matched.get("station", ""),
                    "fullName": matched.get("fullName"),
                    "token": token
                }
                active_sessions[token] = session
                save_json(SESSIONS_FILE, active_sessions)
                add_system_log("HỆ THỐNG", f"{matched.get('fullName')} đăng nhập thành công.", "SUCCESS")
                self._send_json({"status": "success", "success": True, "message": f"Chào mừng {matched.get('fullName')}!", "token": token, "user": session})
            else:
                self._send_json({"error": "Tên đăng nhập hoặc mật khẩu không chính xác.", "success": False, "message": "Tên đăng nhập hoặc mật khẩu không đúng."}, 401)
            return

        # 2. Đăng xuất
        elif path == "/api/auth/logout":
            token = body.get("token") or self._get_auth_token_from_header()
            if token in active_sessions:
                del active_sessions[token]
                save_json(SESSIONS_FILE, active_sessions)
            self._send_json({"status": "success", "message": "Đã đăng xuất thành công."})
            return

        # 3. Trò chuyện Trí tuệ Nhân tạo cùng Bé Robi
        elif path == "/api/ai/chat":
            user_msg = (body.get("message") or body.get("query") or "").strip()
            if not user_msg:
                self._send_json({"error": "Tin nhắn không được để trống.", "success": False}, 400)
                return

            user = self._get_auth_user()
            role = body.get("role") or (user.get("role") if user else "guest")

            # Kiểm duyệt bảo mật query
            is_safe, refusal = check_ai_security(user_msg)
            if not is_safe:
                self._send_json({"status": "refused", "success": True, "reply": refusal, "emotion": "thinking"})
                return

            config = load_json(AI_CONFIG_FILE, {})
            api_key = config.get("apiKey", "").strip()
            provider = config.get("provider", "gemini")

            # Nếu có cấu hình Cloud AI API
            if api_key and provider in ["gemini", "openai"]:
                try:
                    scoped_context = build_scoped_ai_context(role, user_msg)
                    system_prompt = (
                        "Bạn là Bé Robi, robot phục vụ thông minh, đáng yêu tại TTTM MegaMall. "
                        "Luôn dùng 100% tiếng Việt thân thiện, vui vẻ, xưng hô 'em' hoặc 'Robi' và gọi khách là 'anh/chị' hoặc 'quý khách'. "
                        "Trả lời súc tích trong 2 đến 3 câu. "
                        f"DỮ LIỆU ĐƯỢC PHÉP TRUY CẬP CHO VAI TRÒ {role.upper()}:\n{scoped_context}"
                    )
                    if provider == "gemini":
                        url = f"https://generativelanguage.googleapis.com/v1beta/models/{config.get('model', 'gemini-1.5-flash')}:generateContent?key={api_key}"
                        payload = {"contents": [{"parts": [{"text": f"HƯỚNG DẪN: {system_prompt}\n\nCÂU HỎI: {user_msg}\n\nROBI TRẢ LỜI:"}]}]}
                        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
                        with urllib.request.urlopen(req, timeout=7) as res:
                            data = json.loads(res.read().decode("utf-8"))
                            ans = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                            robot_state["emotion"] = "happy"
                            self._send_json({"status": "success", "success": True, "reply": ans, "emotion": "happy"})
                            return
                except Exception as e:
                    print(f"[AI] Gọi cloud thất bại: {e}. Chuyển sang phản hồi nội bộ.")

            # Trợ lý nội bộ Bé Robi (Hoạt động ổn định 100% không lo rớt mạng)
            res = generate_robi_reply(role, user_msg)
            robot_state["emotion"] = res.get("emotion", "happy")
            self._send_json({"status": "success", "success": True, "reply": res["reply"], "emotion": res["emotion"]})
            return

        # 4A. Xác nhận đã đặt hàng lên nóc robot -> Chỉ cho phép khi robot ĐÃ ĐẾN điểm lấy (AT_PICKUP)
        elif path == "/api/missions/loaded":
            user = self._get_auth_user()
            if not user or user.get("role") not in ["admin", "manager"]:
                self._send_json({"error": "Chỉ nhân viên điểm trạm hoặc Quản trị viên mới có quyền xác nhận đặt hàng."}, 403)
                return

            sync_mission_workflow_with_navigator()
            mission_id = str(body.get("missionId", "")).strip()
            missions = load_json(MISSIONS_FILE, [])
            matched = next((m for m in missions if m.get("id") == mission_id), None)
            if not matched:
                self._send_json({"error": "Không tìm thấy đơn hàng cần xác nhận."}, 404)
                return
            user_station = str(user.get("station", "")).strip()
            if user_station and user_station != matched.get("store"):
                self._send_json({"error": f"Chỉ tài khoản {matched.get('store')} mới được bấm xác nhận đã đặt bưu phẩm cho đơn này."}, 403)
                return
            if matched.get("status") == "GOING_TO_PICKUP":
                self._send_json({"error": f"Bé Robi vẫn đang trên đường đến {matched.get('store')}. Vui lòng đợi robot đến nơi rồi mới đặt hàng."}, 400)
                return
            if matched.get("status") != "AT_PICKUP":
                self._send_json({"error": "Đơn hàng này không ở trạng thái chờ đặt hàng lên nóc."}, 400)
                return

            matched["status"] = "GOING_TO_DROPOFF"
            matched["loadedAt"] = datetime.datetime.now().strftime("%H:%M:%S")
            save_json(MISSIONS_FILE, missions)

            dest_store = matched.get("destination", "Điểm phụ 1")
            robot_state["nav_state"] = "FOLLOW_LINE"
            robot_state["target_store"] = dest_store
            nav_path = []
            if navigator:
                nav_res = navigator.start_navigation(dest_store, patrol=False)
                nav_path = nav_res.get("path", [])

            robot_state["emotion"] = "happy"
            add_system_log("GIAO HÀNG", f"Nhân viên đã để bưu phẩm đơn #{matched['id']} và xác nhận. Robot bắt đầu chạy tới '{dest_store}'.", "INFO")
            add_station_notification(
                dest_store,
                matched["id"],
                f"Robot đang giao đơn {matched['id']} đến bạn",
                f"Nhân viên {matched.get('store')} đã đặt '{matched.get('item')}' lên robot. Robot đang di chuyển đến {dest_store}.",
                "info",
            )
            self._send_json({
                "status": "success",
                "success": True,
                "message": f"Đã xác nhận để bưu phẩm! Bé Robi đang di chuyển đến {dest_store}.",
                "mission": matched,
                "path": nav_path
            })
            return

        # 4B. Nhân viên điểm nhận xác nhận đã lấy đồ -> Chỉ cho phép khi robot ĐÃ ĐẾN điểm giao (AT_DROPOFF)
        elif path in ["/api/missions/complete", "/api/missions/confirm", "/api/missions/unlock"]:
            user = self._get_auth_user()
            sync_mission_workflow_with_navigator()
            mission_id = str(body.get("missionId", "")).strip()
            missions = load_json(MISSIONS_FILE, [])

            matched = next((m for m in missions if m.get("id") == mission_id), None) if mission_id else next((m for m in missions if m.get("status") == "AT_DROPOFF"), None)

            if not matched:
                self._send_json({"error": "Hiện không có đơn hàng nào đang chờ hoàn tất trên robot.", "success": False}, 404)
                return

            user_station = str(user.get("station", "")).strip() if user else ""
            if user_station and user_station != matched.get("destination"):
                self._send_json({"error": f"Chỉ tài khoản {matched.get('destination')} mới được xác nhận đã nhận bưu phẩm cho đơn này.", "success": False}, 403)
                return

            if matched.get("status") != "AT_DROPOFF":
                self._send_json({"error": f"Bé Robi vẫn đang di chuyển tới {matched.get('destination')}. Vui lòng đợi robot đến nơi rồi mới xác nhận kết thúc đơn.", "success": False}, 400)
                return

            matched["status"] = "COMPLETED"
            matched["completedAt"] = datetime.datetime.now().strftime("%H:%M - %d/%m/%Y")
            save_json(MISSIONS_FILE, missions)

            return_path = []
            if navigator:
                nav_res = navigator.start_navigation("Điểm chính", patrol=False, face_home_after=True)
                return_path = nav_res.get("path", [])

            robot_state["emotion"] = "laughing"
            add_system_log("GIAO HÀNG", f"Đã nhận bưu phẩm đơn #{matched.get('id')} tại '{matched.get('destination')}'. Robot tự động quay đầu về lại Điểm chính.", "SUCCESS")
            add_station_notification(
                matched.get("store", ""),
                matched.get("id", ""),
                f"Đơn {matched.get('id')} đã giao thành công!",
                f"Nhân viên {matched.get('destination')} đã xác nhận nhận '{matched.get('item')}'. Robot đang tự động quay về Điểm chính.",
                "success",
            )

            self._send_json({
                "status": "success",
                "success": True,
                "message": f"Đã giao xong đơn #{matched.get('id')}! Bé Robi đang tự động quay lại Điểm chính.",
                "store": matched.get("store"),
                "destination": matched.get("destination"),
                "item": matched.get("item"),
                "path": return_path
            })
            return

        elif path == "/api/notifications/read":
            user = self._get_auth_user()
            if not user:
                self._send_json({"status": "ok"})
                return
            username = str(user.get("username", ""))
            user_station = str(user.get("station", "")).strip()
            all_ntfs = load_json(NOTIFICATIONS_FILE, [])
            for n in all_ntfs:
                if not user_station or n.get("station") == user_station:
                    rb = n.get("readBy") or []
                    if username not in rb:
                        rb.append(username)
                        n["readBy"] = rb
            save_json(NOTIFICATIONS_FILE, all_ntfs)
            self._send_json({"status": "ok", "unread_count": 0})
            return

        # 5. Tạo đơn giao hàng nội bộ giữa các cửa hàng -> Robot tự động chạy tới cửa hàng lấy hàng
        elif path in ["/api/missions/create", "/api/missions"]:
            user = self._get_auth_user()
            if not user or user.get("role") not in ["admin", "manager"]:
                self._send_json({"error": "Chỉ Điều phối viên hoặc Quản trị viên mới có quyền tạo đơn giao hàng."}, 403)
                return

            store = body.get("store", "").strip()
            destination = body.get("destination", "").strip()
            receiver = (body.get("receiver") or body.get("customer") or "").strip()
            item = body.get("item", "").strip()

            if not store or not destination or not item:
                self._send_json({"error": "Vui lòng chọn cửa hàng lấy, cửa hàng nhận và nhập nội dung hàng hóa."}, 400)
                return

            if store.lower() == destination.lower():
                self._send_json({"error": "Cửa hàng lấy hàng và cửa hàng nhận hàng không được trùng nhau."}, 400)
                return

            missions = load_json(MISSIONS_FILE, [])
            new_m = {
                "id": f"ĐƠN-{len(missions)+1:03d}",
                "store": store,
                "destination": destination,
                "customer": receiver or f"Nhân viên {destination}",
                "item": item,
                "status": "GOING_TO_PICKUP",
                "createdAt": datetime.datetime.now().strftime("%H:%M - %d/%m/%Y")
            }
            missions.insert(0, new_m)
            save_json(MISSIONS_FILE, missions)

            robot_state["nav_state"] = "FOLLOW_LINE"
            robot_state["target_store"] = store
            nav_path = []
            if navigator:
                nav_res = navigator.start_navigation(store, patrol=False)
                nav_path = nav_res.get("path", [])
            sync_mission_workflow_with_navigator()
            # Đọc lại trạng thái mới nhất (nếu robot đang đứng sẵn ở điểm lấy sẽ chuyển ngay AT_PICKUP)
            missions_latest = load_json(MISSIONS_FILE, [])
            cur_m = next((m for m in missions_latest if m.get("id") == new_m["id"]), new_m)

            add_system_log("GIAO HÀNG", f"Tạo đơn #{new_m['id']}: {store} → {destination} ({item}).", "INFO")
            if cur_m.get("status") != "AT_PICKUP":
                add_station_notification(
                    store,
                    new_m["id"],
                    f"Đơn mới {new_m['id']}: Robot đang đến {store}",
                    f"Chuẩn bị bưu phẩm '{item}' để gửi sang {destination}.",
                    "info",
                )
            add_station_notification(
                destination,
                new_m["id"],
                f"Sắp có đơn {new_m['id']} từ {store}",
                f"Bưu phẩm '{item}' chuẩn bị được robot giao đến {destination}.",
                "info",
            )

            msg_txt = (
                f"Robot đang ở sẵn {store}! Vui lòng đặt bưu phẩm lên robot và bấm xác nhận đi giao."
                if cur_m.get("status") == "AT_PICKUP"
                else f"Đã tạo đơn #{new_m['id']}! Robot đang đi đến {store} để lấy hàng."
            )
            self._send_json({
                "status": "success",
                "success": True,
                "message": msg_txt,
                "mission": cur_m,
                "path": nav_path
            })
            return

        # 6. Điều khiển di chuyển Robot
        elif path in ["/api/control", "/api/motor/control"]:
            user = self._get_auth_user()
            if not user or user.get("role") not in ["admin", "manager"]:
                self._send_json({"error": "Chỉ Quản lý mới có quyền điều khiển di chuyển robot."}, 403)
                return

            action = body.get("action", "stop").lower()

            # Điều hướng tự hành thời gian thực tới điểm đích (bám line + né vật cản + nhận diện góc cua)
            if action == "navigate_to":
                target = body.get("target", "Điểm chính")
                if navigator:
                    res = navigator.start_navigation(target, patrol=False)
                    self._send_json({
                        "status": "ok",
                        "success": True,
                        "target": target,
                        "path": res.get("path", []),
                        "map_x": robot_state["map_x"],
                        "map_y": robot_state["map_y"],
                        "heading": robot_state["heading"],
                        "location": robot_state["current_location"]
                    })
                    return

            speed = int(body.get("speed", robot_state["speed"]))
            speed = max(20, min(100, speed))
            robot_state["speed"] = speed

            dir_map = {
                "forward": "Đang tiến",
                "backward": "Đang lùi",
                "reverse": "Đang lùi",
                "turn_left": "Đang rẽ trái",
                "turn_right": "Đang rẽ phải",
                "strafe_left": "Dạt sang trái",
                "strafe_right": "Dạt sang phải",
                "stop": "Đứng yên",
                "brake": "Đã phanh"
            }
            robot_state["direction"] = dir_map.get(action, "Đang di chuyển")

            # Cập nhật vị trí và góc quay hướng trên bản đồ 2D siêu thị
            step = (speed / 100.0) * 18.0
            heading = robot_state.get("heading", 0.0)
            map_x = robot_state.get("map_x", 480.0)
            map_y = robot_state.get("map_y", 280.0)

            if action == "turn_left":
                heading = (heading - 25.0) % 360.0
            elif action == "turn_right":
                heading = (heading + 25.0) % 360.0
            elif action == "forward":
                rad = math.radians(heading)
                map_x += math.sin(rad) * step
                map_y -= math.cos(rad) * step
            elif action in ["backward", "reverse"]:
                rad = math.radians(heading)
                map_x -= math.sin(rad) * (step * 0.7)
                map_y += math.cos(rad) * (step * 0.7)
            elif action == "strafe_left":
                rad = math.radians(heading)
                map_x -= math.cos(rad) * (step * 0.7)
                map_y -= math.sin(rad) * (step * 0.7)
            elif action == "strafe_right":
                rad = math.radians(heading)
                map_x += math.cos(rad) * (step * 0.7)
                map_y += math.sin(rad) * (step * 0.7)

            # Giới hạn trong khuôn viên siêu thị (60 <= x <= 1140, 60 <= y <= 700)
            map_x = max(60.0, min(1140.0, map_x))
            map_y = max(60.0, min(700.0, map_y))

            robot_state["heading"] = round(heading, 1)
            robot_state["map_x"] = round(map_x, 1)
            robot_state["map_y"] = round(map_y, 1)
            if navigator:
                navigator.sync_manual_pose(map_x, map_y, heading)

            # Cập nhật nhãn vị trí hiển thị theo bản đồ 1 điểm chính + 2 điểm phụ
            if map_x > 800:
                robot_state["current_location"] = "Điểm chính"
            elif map_x < 380 and map_y > 380:
                robot_state["current_location"] = "Điểm phụ 2"
            elif map_x < 380:
                robot_state["current_location"] = "Góc cua trái"
            elif map_y > 380:
                robot_state["current_location"] = "Điểm phụ 1"
            else:
                robot_state["current_location"] = "Ngã ba giữa"

            if action != "stop" and (time.time() - robot_state.get("last_log_drive", 0) > 4):
                robot_state["last_log_drive"] = time.time()
                add_system_log("ĐIỀU HƯỚNG", f"{robot_state['direction']} ({speed}%).", "INFO")

            if robot_hw:
                if action == "forward": robot_hw.forward(speed)
                elif action in ["backward", "reverse"]: robot_hw.reverse(speed)
                elif action == "turn_left": robot_hw.turn_left(speed)
                elif action == "turn_right": robot_hw.turn_right(speed)
                elif action == "spin_left": robot_hw.spin_left(speed)
                elif action == "spin_right": robot_hw.spin_right(speed)
                elif action == "strafe_left": robot_hw.strafe_left(speed)
                elif action == "strafe_right": robot_hw.strafe_right(speed)
                elif action == "stop": robot_hw.stop()
                elif action == "brake": robot_hw.brake()

            self._send_json({
                "status": "ok",
                "success": True,
                "direction": robot_state["direction"],
                "speed": speed,
                "map_x": robot_state["map_x"],
                "map_y": robot_state["map_y"],
                "heading": robot_state["heading"],
                "location": robot_state["current_location"]
            })
            return

        # 6B. Điều hướng tự hành thời gian thực (Khách hàng được nhờ dẫn đường tới cửa hàng; Tuần tra chỉ dành cho Quản lý)
        elif path == "/api/nav/start":
            user = self._get_auth_user()
            is_staff = bool(user and user.get("role") in ["admin", "manager"])
            if body.get("patrol") and not is_staff:
                self._send_json({"error": "Chỉ Điều phối viên hoặc Quản trị viên mới có quyền bật chế độ tuần tra."}, 403)
                return
            if not navigator:
                self._send_json({"error": "Bộ điều hướng tự hành chưa sẵn sàng."}, 500)
                return

            # Nếu là khách nhờ dẫn đường trong lúc robot đang bận giao hàng nội bộ
            if not is_staff:
                missions = load_json(MISSIONS_FILE, [])
                busy = any(m.get("status") in ["GOING_TO_PICKUP", "GOING_TO_DROPOFF"] for m in missions)
                if busy:
                    self._send_json({"error": "Bé Robi hiện đang bận giao đơn hàng nội bộ. Quý khách vui lòng đợi trong giây lát nhé!"}, 409)
                    return

            if body.get("patrol"):
                res = navigator.start_patrol()
            else:
                target = body.get("target", "Điểm chính")
                robot_state["nav_state"] = "FOLLOW_LINE"
                robot_state["target_store"] = target
                res = navigator.start_navigation(target, patrol=False)
                if not is_staff:
                    add_system_log("DẪN ĐƯỜNG", f"Khách hàng nhờ Bé Robi dẫn đường đến {target}.", "INFO")
            self._send_json(res)
            return

        elif path == "/api/nav/set_position":
            user = self._get_auth_user()
            if not user or user.get("role") not in ["admin", "manager", "staff"]:
                self._send_json({"error": "Chỉ Nhân viên, Quản lý hoặc Quản trị viên mới có quyền đặt vị trí ban đầu của robot."}, 403)
                return
            station = str(body.get("station", "")).strip()
            if not station:
                self._send_json({"error": "Vui lòng chọn điểm vị trí ban đầu (Điểm chính, Điểm phụ 1 hoặc Điểm phụ 2)."}, 400)
                return
            if navigator:
                res = navigator.set_initial_station(station)
                if not res.get("success"):
                    self._send_json({"error": res.get("error", "Không thể đặt vị trí.")}, 400)
                    return
                self._send_json(res)
                return
            self._send_json({"error": "Bộ điều hướng chưa sẵn sàng."}, 500)
            return

        elif path == "/api/nav/stop":
            user = self._get_auth_user()
            if not user or user.get("role") not in ["admin", "manager"]:
                self._send_json({"error": "Chỉ Quản lý mới có quyền dừng chế độ tự hành."}, 403)
                return
            if navigator:
                navigator.stop_navigation(emergency=False)
            self._send_json({"status": "ok", "success": True, "message": "Đã dừng chế độ tự hành bám line."})
            return

        elif path == "/api/nav/obstacle":
            user = self._get_auth_user()
            if not user or user.get("role") not in ["admin", "manager"]:
                self._send_json({"error": "Chỉ Quản lý mới có quyền quản lý vật cản thử nghiệm."}, 403)
                return
            if not navigator:
                self._send_json({"error": "Bộ điều hướng chưa sẵn sàng."}, 500)
                return
            if body.get("action") == "clear":
                navigator.clear_obstacles()
                self._send_json({"status": "ok", "success": True, "obstacles": []})
            else:
                obs = navigator.add_obstacle(body.get("x"), body.get("y"), body.get("r", 15.0))
                self._send_json({"status": "ok", "success": True, "obstacle": obs, "obstacles": list(navigator.obstacles)})
            return

        # 7. Dừng khẩn cấp
        elif path == "/api/motor/emergency":
            if navigator:
                navigator.stop_navigation(emergency=True)
            else:
                robot_state["direction"] = "DỪNG KHẨN CẤP"
                robot_state["status_text"] = "Đã dừng khẩn cấp"
                if robot_hw:
                    robot_hw.brake()
                    robot_hw.disable()
            add_system_log("ĐIỀU HƯỚNG", "Kích hoạt lệnh DỪNG KHẨN CẤP (Phanh cứng & ngắt động cơ).", "WARNING")
            self._send_json({"status": "ok", "success": True, "message": "Đã phanh cứng và dừng robot khẩn cấp!"})
            return

        # 8. Quản lý tài khoản (Admin)
        elif path in ["/api/users/create", "/api/admin/users/create"]:
            user = self._get_auth_user()
            if not user or user.get("role") != "admin":
                self._send_json({"error": "Chỉ Quản trị viên mới có quyền tạo tài khoản."}, 403)
                return

            username = body.get("username", "").strip()
            password = body.get("password", "").strip()
            fullName = (body.get("fullName") or body.get("full_name") or "").strip()
            if not username or not password or not fullName:
                self._send_json({"error": "Vui lòng điền đủ thông tin."}, 400)
                return

            users = load_json(USERS_FILE, [])
            if any(u.get("username") == username for u in users):
                self._send_json({"error": "Tên đăng nhập đã tồn tại."}, 400)
                return

            new_u = {
                "id": f"usr_{secrets.token_hex(3)}",
                "username": username,
                "password": password,
                "role": body.get("role", "manager"),
                "fullName": fullName,
                "phone": body.get("phone", ""),
                "isActive": True,
                "createdAt": datetime.datetime.now().strftime("%d/%m/%Y")
            }
            users.append(new_u)
            save_json(USERS_FILE, users)
            self._send_json({"status": "success", "message": "Đã thêm nhân viên thành công!"})
            return

        # 9. Bật/Khóa tài khoản
        elif path == "/api/users/toggle":
            user = self._get_auth_user()
            if not user or user.get("role") != "admin":
                self._send_json({"error": "Chỉ Quản trị viên mới có quyền."}, 403)
                return

            uid = body.get("userId")
            users = load_json(USERS_FILE, [])
            for u in users:
                if u.get("id") == uid:
                    if u.get("role") == "admin":
                        self._send_json({"error": "Không thể khóa Admin gốc."}, 400)
                        return
                    u["isActive"] = not u.get("isActive", True)
                    save_json(USERS_FILE, users)
                    self._send_json({"status": "success", "isActive": u["isActive"]})
                    return
            self._send_json({"error": "Không tìm thấy tài khoản."}, 404)
            return

        # 10. Lưu cấu hình AI (Admin)
        elif path == "/api/ai/config":
            user = self._get_auth_user()
            if not user or user.get("role") != "admin":
                self._send_json({"error": "Chỉ Admin mới có quyền cấu hình AI."}, 403)
                return

            config = load_json(AI_CONFIG_FILE, {})
            if "provider" in body: config["provider"] = body["provider"]
            if "model" in body: config["model"] = body["model"]
            if "apiKey" in body and body["apiKey"] != "********":
                config["apiKey"] = body["apiKey"]
            save_json(AI_CONFIG_FILE, config)
            self._send_json({"status": "success", "message": "Đã lưu thiết lập AI thành công!"})
            return

        self._send_json({"error": "Không tìm thấy yêu cầu."}, 404)

    def _get_auth_token_from_header(self):
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return auth[7:].strip()
        return ""


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


def shutdown_all():
    """Dừng toàn bộ bộ điều hướng, camera, phanh & ngắt động cơ, giải phóng GPIO khi bấm Ctrl+C."""
    try:
        camera_streamer.stop()
    except Exception:
        pass
    if navigator:
        try:
            navigator._stop_event.set()
            navigator.stop_navigation(emergency=True)
        except Exception:
            pass
    if robot_hw:
        for fn in ("brake", "stop", "disable", "cleanup"):
            try:
                method = getattr(robot_hw, fn, None)
                if callable(method):
                    method()
            except Exception:
                pass
    for dev in (sonar_hw, line_hw):
        if dev is not None:
            for fn in ("cleanup", "close"):
                try:
                    method = getattr(dev, fn, None)
                    if callable(method):
                        method()
                except Exception:
                    pass


def run_server(port=8080):
    server_address = ("", port)
    httpd = ThreadedHTTPServer(server_address, RobiServerHandler)
    print("=" * 65)
    print("✨ MÁY CHỦ BÉ ROBI - ROBOT PHỤC VỤ THÔNG MINH MEGAMALL")
    print(f"🌐 Truy cập ngay tại: http://localhost:{port}")
    print(f"📱 Các đường dẫn: /home, /nhan-hang, /map, /chat, /dieu-hanh, /cai-dat")
    print("🛑 Nhấn Ctrl+C để dừng toàn bộ máy chủ, bộ điều hướng và 4 động cơ.")
    print("=" * 65)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[DỪNG] Đã nhận Ctrl+C -> Đang dừng toàn bộ động cơ, điều hướng và máy chủ...")
    finally:
        shutdown_all()
        try:
            httpd.server_close()
        except Exception:
            pass
        print("[OK] Đã dừng toàn bộ động cơ, giải phóng GPIO và tắt máy chủ an toàn.")


if __name__ == "__main__":
    port = 8080
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            pass
    run_server(port)
