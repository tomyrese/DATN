"""
ROBOT 4WD DÒ LINE 3 MẮT (lio.py) + 2x HC-SR04 VUÔNG GÓC TRÁI/PHẢI (hc.py) + CAMERA AI TFLite (test_bottle_cam.py) + OLED 1.3"

Quy trình né chai nước dạng Hình Thang 7 pha (đi ngang ra -> đi thẳng vượt chai -> đi ngang về đúng line):
  0. FOLLOW_LINE        : Dò line 3 mắt mượt (giữ nguyên cấu hình lio.py).
                          Khi Camera xác nhận chai nước (ID 43) đủ gần ở hành lang giữa -> phanh dừng & kiểm tra.
  1. AVOID_CHECK        : Đo trung vị 2 HC-SR04 vuông góc Trái/Phải xem bên nào trống (>= 30cm).
                          Nếu 2 bên đều bị chặn -> AVOID_BLOCKED (chờ trống hoặc chai được nhấc đi).
  2. AVOID_LEAVE_TURN   : Xoay gọn ra hướng trống ~45-55° (kết hợp Camera canh chai trượt khỏi tâm, có chặn min/max).
  3. AVOID_LEAVE_FWD    : Tiến chéo 1 đoạn ra ngang khỏi bề rộng chai (canh HC-SR04 bên đang né chống đụng tường).
  4. AVOID_STRAIGHTEN   : Trả lái ngược lại đúng góc vừa xoay để thân xe song song lại với line.
  5. AVOID_PASS         : Chạy thẳng song song vượt qua chai. Dùng HC-SR04 bên phía chai nước theo dõi
                          khi nào thân chai đi qua hết + cộng thêm đoạn thoát đuôi xe.
  6. AVOID_RETURN_TURN  : Xoay hướng quay ngược vào đường line.
  7. AVOID_RETURN_SEARCH: Tiến chéo chậm vào đường chính đến khi 3 mắt bắt lại vạch đen.
  8. AVOID_ALIGN        : Nắn thẳng đầu xe dọc theo line (tối thiểu MIN_ALIGN_TIME) rồi trả về FOLLOW_LINE + cooldown.
"""

import os
import threading
import time
import urllib.request

import cv2
import numpy as np
from gpiozero import DigitalInputDevice, DigitalOutputDevice, PWMOutputDevice
from luma.core.interface.serial import i2c
from luma.core.render import canvas
from luma.oled.device import sh1106

# ==================== 1. CẤU HÌNH AI CAMERA NHẬN CHAI NƯỚC (ĐỒNG BỘ test_bottle_cam.py) ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(BASE_DIR, "models")
MODEL_PATH = os.path.join(MODEL_DIR, "efficientdet_lite0_rpi.tflite")
MODEL_URL = (
    "https://storage.googleapis.com/download.tensorflow.org/models/tflite/"
    "task_library/object_detection/rpi/lite-model_efficientdet_lite0_detection_metadata_1.tflite"
)

BOTTLE_IDS = {43}                # Đúng ID 'bottle' của model EfficientDet-Lite0 RPi (COCO 90-class, 0-indexed)
BOTTLE_LIKE_IDS = {43, 45, 46, 85}  # bottle, wine glass, cup, vase -> KHÔNG loại chai khi trùng các class giống chai này
BOTTLE_CONF_THRESH = 0.35        # Ngưỡng tin cậy nhận diện chai nước (nhạy hơn khi xe đang chạy rung lắc)
BOTTLE_FAST_CONF = 0.48          # Nếu tin cậy >= 0.48 & đủ gần -> kích hoạt né NGAY 1 khung hình (không chờ khung 2)
OTHER_CONFLICT_THRESH = 0.40     # Chỉ loại nếu vật thể khác (xe máy, người, ghế...) có độ tin cậy >= chai nước
MIN_ASPECT_HW = 1.05             # Cho phép h/w >= 1.05 (phòng khi chai sát mũi xe bị cắt bớt phần đáy)
MAX_ASPECT_HW = 5.00
NMS_IOU_THRESH = 0.45
CONFLICT_IOU_THRESH = 0.55

BOTTLE_CENTER_MIN_X = 0.18       # Vùng hành lang trước mũi xe (18% -> 82% bề ngang ảnh)
BOTTLE_CENTER_MAX_X = 0.82
BOTTLE_TRIGGER_H_RATIO = 0.26    # Chai chiếm >= 26% chiều cao ảnh -> đủ gần (~30-40cm) để bắt đầu né
BOTTLE_CONFIRM_FRAMES = 2        # Số khung xác nhận cho mức tin cậy thấp (0.35 - 0.47)

# Tối ưu tiết kiệm điện nhưng vẫn giữ tốc độ màn trập đủ nhanh tránh nhòe ảnh khi xe đang chạy
CAM_WIDTH, CAM_HEIGHT = 320, 240
CAM_FPS = 20                     # 20fps (shutter <= 50ms) tránh nhòe chuyển động khi xe chạy
AI_THREADS = 2
TARGET_AI_FPS = 8.0
CAM_FLIP_180 = False             # Đặt True nếu camera lắp ngược 180°

# ==================== 2. CẤU HÌNH DÒ LINE 3 MẮT & TỐC ĐỘ 4WD (ĐỒNG BỘ lio.py) ====================
BLACK_IS_LOW = True              # True: 0=Đen, 1=Trắng | False: 1=Đen, 0=Trắng
SWAP_LR = False                  # Đặt True nếu lắp ngược mắt Trái/Phải
SENSOR_SAMPLES = 5
SENSOR_SAMPLE_DELAY = 0.0002

PWM_FREQ = 1000
BASE_SPEED = 0.26                # Tốc độ đi thẳng đúng tâm line
DRIFT_SOFT_OUTER = 0.27          # Lệch nhẹ (1,1,0) / (0,1,1)
DRIFT_SOFT_INNER = 0.16
DRIFT_HARD_OUTER = 0.28          # Mắt giữa mất line, mắt ngoài thấy -> kéo về đường chính
DRIFT_HARD_INNER = 0.0
LOST_GRACE_TIME = 0.35           # Chờ ngắn chống lọt khe rồi dừng an toàn
STOP_ON_ALL_BLACK = True
ALL_BLACK_CONFIRM_TIME = 0.30

# ==================== 3. CẤU HÌNH 2x HC-SR04 VUÔNG GÓC TRÁI/PHẢI & QUỸ ĐẠO NÉ ====================
SIDE_CLEAR_CM = 30.0             # Khoảng trống tối thiểu (cm) bên Trái/Phải để được phép né sang bên đó
SIDE_DANGER_CM = 16.0            # Khoảng cách nguy hiểm bên hông hướng đi ngang -> trả lái đi thẳng tiếp
BOTTLE_BESIDE_CM = 30.0          # Ngưỡng HC-SR04 phía bên line/chai xác nhận còn vật cản -> tiếp tục đi thẳng
RETURN_BLOCK_CM = 24.0           # Ngưỡng HC-SR04 khi đang đi ngang về line thấy vật cản -> hủy rẽ, đi thẳng tiếp
US_INTERVAL = 0.045              # Luân phiên đo Trái/Phải mỗi 45ms tránh nhiễu chéo (tương đương hc.py)

# Tốc độ & thời gian cho các pha né khi không có line (tinh chỉnh nhanh theo ma sát sàn thực tế)
AVOID_SPEED = 0.25               # Tốc độ chạy thẳng vượt chai & tiến lệch ngang
AVOID_SEARCH_SPEED = 0.22        # Tốc độ tiến chậm đón vạch đen khi quay về
AVOID_TURN_OUTER = 0.34          # Bánh ngoài khi xoay góc ~45-55°
AVOID_TURN_INNER = -0.14         # Bánh trong lùi nhẹ giúp xe 4WD xoay gọn tại chỗ, ít trượt

MIN_LEAVE_TURN_TIME = 0.38       # Thời gian xoay tối thiểu khi rời line (~45°)
MAX_LEAVE_TURN_TIME = 0.62       # Giới hạn xoay tối đa (dù camera vẫn thấy chai)
LEAVE_FWD_TIME = 0.48            # Thời gian chạy thẳng chéo ra ngang để thoát bề rộng chai + xe
STRAIGHTEN_RATIO = 0.92          # Tỉ lệ thời gian trả lái song song so với góc vừa xoay ở pha rời line
MIN_PASS_TIME = 0.75             # Thời gian tối thiểu chạy thẳng song song vượt thân chai
MAX_PASS_TIME = 4.50             # Giới hạn tối đa khi HC-SR04 vẫn thấy vật cản liên tiếp bên hông -> cứ đi thẳng tiếp
TAIL_CLEAR_TIME = 0.28           # Cộng thêm sau khi siêu âm thấy đã qua vật cản để đuôi xe vượt hẳn
RETURN_TURN_TIME = 0.50          # Thời gian xoay ngược hướng vào đường chính (~45-55°)
MAX_RETURN_SEARCH_TIME = 3.00    # Thời gian tối đa đi chéo tìm lại vạch đen
ALIGN_STEP_FWD_TIME = 0.16       # Khi mắt GIỮA (C) chạm line -> tiến nhích 0.16s đưa tâm xe vào vạch trước khi xoay
ALIGN_PIVOT_SPEED = 0.30         # Tốc độ xoay tại chỗ (bánh ngoài +0.30, bánh trong -0.30) để căn đúng hướng line
MIN_ALIGN_PIVOT_TIME = 0.18      # Xoay tối thiểu 0.18s tránh thoát sớm khi vạch chưa rời mắt C
MAX_ALIGN_PIVOT_TIME = 0.85      # Giới hạn tối đa pha xoay căn hướng
AVOID_COOLDOWN = 0.35            # Nghỉ rất ngắn (0.35s) để lấy khung hình mới -> sẵn sàng né ngay chai thứ 2, 3...

LOOP_DELAY = 0.005               # ~200 Hz vòng điều khiển chính
PRINT_INTERVAL = 0.10
OLED_INTERVAL = 0.15

# ==================== 4. CẤU HÌNH CHÂN GPIO (ĐỒNG BỘ lio.py & hc.py) ====================
# Dò line 3 mắt
LINE_L = DigitalInputDevice(10, pull_up=None, active_state=True)  # Pin 19
LINE_C = DigitalInputDevice(9, pull_up=None, active_state=True)   # Pin 21
LINE_R = DigitalInputDevice(11, pull_up=None, active_state=True)  # Pin 23

# Cảm biến siêu âm Trái (U_US1) & Phải (U_US2) gắn vuông góc 2 bên hông
TRIG_L = DigitalOutputDevice(17, initial_value=False)             # Pin 11
ECHO_L = DigitalInputDevice(27, pull_up=None, active_state=True)  # Pin 13
TRIG_R = DigitalOutputDevice(23, initial_value=False)             # Pin 16
ECHO_R = DigitalInputDevice(24, pull_up=None, active_state=True)  # Pin 18

# TB6612 TRÁI (U_TB1)
PWMA_L = PWMOutputDevice(13, frequency=PWM_FREQ)                  # Pin 33
AIN2_L = DigitalOutputDevice(19)                                  # Pin 35
AIN1_L = DigitalOutputDevice(26)                                  # Pin 37

# TB6612 PHẢI (U_TB2 - đã đảo chân tiến cùng chiều bánh trái)
PWMA_R = PWMOutputDevice(12, frequency=PWM_FREQ)                  # Pin 32
AIN2_R = DigitalOutputDevice(16)                                  # Pin 36
AIN1_R = DigitalOutputDevice(20)                                  # Pin 38

# Màn hình OLED 1.3" SH1106 trên I2C Port 1 (không làm crash chương trình nếu lỏng dây/không cắm OLED)
device = None
try:
    serial = i2c(port=1, address=0x3C)
    device = sh1106(serial, width=128, height=64)
    print("[OLED] Đã kết nối màn hình SH1106 (0x3C).")
except Exception as e:
    print(f"[CANH BAO OLED] Không kết nối được OLED I2C 0x3C ({e}) -> Vẫn chạy robot bình thường không cần OLED.")

# ==================== 5. TRẠNG THÁI CHIA SẺ ĐA LUỒNG ====================
stop_event = threading.Event()
cam_lock = threading.Lock()
oled_lock = threading.Lock()

cam_state = {
    "ready": False,
    "error": "",
    "bottle_found": False,
    "bottle_cx": 0.5,
    "bottle_xmin": 0.5,
    "bottle_xmax": 0.5,
    "bottle_w": 0.0,
    "bottle_h": 0.0,
    "bottle_conf": 0.0,
    "fps": 0.0,
    "confirm_count": 0,
    "reset_req": False,
}

oled_state = {
    "val_l": 0,
    "val_c": 0,
    "val_r": 0,
    "dist_l": None,
    "dist_r": None,
    "bottle": False,
    "status": "KHOI DONG...",
    "speed_l": 0.0,
    "speed_r": 0.0,
}


# ==================== 6. HÀM PHẦN CỨNG ĐỘNG CƠ, LINE & SIÊU ÂM ====================
def clamp(val, low, high):
    return max(low, min(high, val))


def read_line():
    """Đọc 3 mắt cảm biến bằng bầu chọn đa số 5 mẫu (chống nhiễu động cơ)."""
    sum_l = sum_c = sum_r = 0
    threshold = (SENSOR_SAMPLES // 2) + 1
    for _ in range(SENSOR_SAMPLES):
        sum_l += int(LINE_L.value)
        sum_c += int(LINE_C.value)
        sum_r += int(LINE_R.value)
        if SENSOR_SAMPLE_DELAY > 0:
            time.sleep(SENSOR_SAMPLE_DELAY)

    raw_l = 1 if sum_l >= threshold else 0
    raw_c = 1 if sum_c >= threshold else 0
    raw_r = 1 if sum_r >= threshold else 0

    if BLACK_IS_LOW:
        val_l, val_c, val_r = 1 - raw_l, 1 - raw_c, 1 - raw_r
    else:
        val_l, val_c, val_r = raw_l, raw_c, raw_r

    if SWAP_LR:
        val_l, val_r = val_r, val_l
        raw_l, raw_r = raw_r, raw_l

    return (val_l, val_c, val_r), (raw_l, raw_c, raw_r)


def get_distance(trig_dev, echo_dev, timeout_s=0.018):
    """Đo khoảng cách HC-SR04 (cm). Trả về None nếu vượt tầm hoặc mất Echo."""
    trig_dev.on()
    time.sleep(0.00001)
    trig_dev.off()

    t_limit = time.perf_counter() + timeout_s
    while echo_dev.value == 0:
        if time.perf_counter() > t_limit:
            return None
    pulse_start = time.perf_counter()

    t_limit = pulse_start + timeout_s
    while echo_dev.value == 1:
        if time.perf_counter() > t_limit:
            return None
    pulse_end = time.perf_counter()

    dist = round(((pulse_end - pulse_start) * 34300.0) / 2.0, 1)
    if dist < 2.0 or dist > 250.0:
        return None
    return dist


def measure_side_median(trig_dev, echo_dev, samples=3):
    """Đo trung vị 3 mẫu khi đứng kiểm tra 2 bên trái/phải để chọn hướng né chính xác."""
    vals = []
    for _ in range(samples):
        d = get_distance(trig_dev, echo_dev)
        if d is not None:
            vals.append(d)
        time.sleep(0.03)
    if not vals:
        return 200.0  # Không có vật cản trong tầm đo -> coi như rất thoáng
    vals.sort()
    return vals[len(vals) // 2]


def drive_motor(in1, in2, pwm, speed, brake=False):
    speed = clamp(speed, -1.0, 1.0)
    if speed > 0:
        in1.on()
        in2.off()
        pwm.value = speed
    elif speed < 0:
        in1.off()
        in2.on()
        pwm.value = abs(speed)
    elif brake:
        in1.on()
        in2.on()
        pwm.value = 1.0
    else:
        in1.off()
        in2.off()
        pwm.value = 0.0


def set_motors(left_speed, right_speed, brake=False):
    drive_motor(AIN1_L, AIN2_L, PWMA_L, left_speed, brake=brake)
    drive_motor(AIN1_R, AIN2_R, PWMA_R, right_speed, brake=brake)


def stop_all():
    set_motors(0.0, 0.0, brake=True)


def release_motors():
    AIN1_L.off(); AIN2_L.off(); PWMA_L.value = 0
    AIN1_R.off(); AIN2_R.off(); PWMA_R.value = 0


def turn_speeds(direction, outer=AVOID_TURN_OUTER, inner=AVOID_TURN_INNER):
    """direction < 0: xoay TRÁI | direction > 0: xoay PHẢI."""
    if direction < 0:
        return inner, outer
    return outer, inner


# ==================== 7. LUỒNG CAMERA + AI NHẬN CHAI NƯỚC (TIẾT KIỆM ĐIỆN & LỌC CHUẨN) ====================
def ensure_model_downloaded():
    os.makedirs(MODEL_DIR, exist_ok=True)
    if not os.path.exists(MODEL_PATH):
        print(f"[AI] Đang tải model EfficientDet-Lite0 RPi (~4.5MB) về {MODEL_PATH}...")
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
        print("[AI] Tải model thành công!")


def create_tflite_interpreter(model_path):
    try:
        from tflite_runtime.interpreter import Interpreter
    except ImportError:
        try:
            from ai_edge_litert.interpreter import Interpreter
        except ImportError:
            from tensorflow.lite.python.interpreter import Interpreter

    interpreter = Interpreter(model_path=model_path, num_threads=AI_THREADS)
    interpreter.allocate_tensors()
    return interpreter


def get_dequant_tensor(interpreter, det):
    arr = np.squeeze(interpreter.get_tensor(det["index"]))
    scale, zp = det.get("quantization", (0.0, 0))
    if arr.dtype != np.float32 and scale and scale > 0:
        arr = (arr.astype(np.float32) - float(zp)) * float(scale)
    else:
        arr = arr.astype(np.float32)
    return arr


def parse_tflite_detections(interpreter, output_details):
    """Phân tách an toàn boxes / classes / scores từ 4 tensor đầu ra của TFLite."""
    boxes = classes = scores = None
    cands = []

    for det in output_details:
        flat = get_dequant_tensor(interpreter, det)
        name = det.get("name", "").lower()

        if flat.ndim == 2 and flat.shape[-1] == 4:
            boxes = flat
        elif flat.ndim == 0 or flat.size == 1:
            continue
        elif flat.ndim == 1:
            if "score" in name:
                scores = flat
            elif "class" in name or "categor" in name:
                classes = flat
            else:
                cands.append(flat)

    if (scores is None or classes is None) and len(cands) >= 2:
        c0, c1 = cands[0], cands[1]
        c0_is_int = bool(np.allclose(c0, np.round(c0), atol=1e-4))
        c1_is_int = bool(np.allclose(c1, np.round(c1), atol=1e-4))
        c0_in_01 = bool(np.min(c0) >= -0.05 and np.max(c0) <= 1.05)
        c1_in_01 = bool(np.min(c1) >= -0.05 and np.max(c1) <= 1.05)

        if c0_is_int and not c1_is_int:
            classes, scores = c0, c1
        elif c1_is_int and not c0_is_int:
            scores, classes = c0, c1
        elif c0_in_01 and not c1_in_01:
            scores, classes = c0, c1
        elif c1_in_01 and not c0_in_01:
            classes, scores = c0, c1
        else:
            classes, scores = c0, c1

    return boxes, classes, scores


def compute_iou(box_a, box_b):
    y1 = max(box_a[0], box_b[0])
    x1 = max(box_a[1], box_b[1])
    y2 = min(box_a[2], box_b[2])
    x2 = min(box_a[3], box_b[3])
    inter = max(0.0, y2 - y1) * max(0.0, x2 - x1)
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, box_a[2] - box_a[0]) * max(0.0, box_a[3] - box_a[1])
    area_b = max(0.0, box_b[2] - box_b[0]) * max(0.0, box_b[3] - box_b[1])
    return inter / max(1e-6, area_a + area_b - inter)


def letterbox_image(img, target_w, target_h):
    h, w = img.shape[:2]
    scale = min(target_w / float(w), target_h / float(h))
    new_w = int(round(w * scale))
    new_h = int(round(h * scale))
    pad_x = (target_w - new_w) // 2
    pad_y = (target_h - new_h) // 2

    canvas_img = np.full((target_h, target_w, 3), 114, dtype=np.uint8)
    canvas_img[pad_y:pad_y + new_h, pad_x:pad_x + new_w] = cv2.resize(img, (new_w, new_h))
    return canvas_img, (pad_x, pad_y, new_w, new_h)


def unletterbox_box(box, in_w, in_h, pad_info):
    pad_x, pad_y, new_w, new_h = pad_info
    ymin, xmin, ymax, xmax = box
    ymin = (ymin * in_h - pad_y) / float(new_h)
    ymax = (ymax * in_h - pad_y) / float(new_h)
    xmin = (xmin * in_w - pad_x) / float(new_w)
    xmax = (xmax * in_w - pad_x) / float(new_w)
    return np.clip([ymin, xmin, ymax, xmax], 0.0, 1.0)


def open_camera():
    """Ưu tiên Camera CSI (picamera2) chế độ tiết kiệm điện, fallback sang Webcam USB."""
    try:
        from picamera2 import Picamera2

        picam2 = Picamera2()
        cfg = picam2.create_preview_configuration(
            main={"size": (CAM_WIDTH, CAM_HEIGHT), "format": "RGB888"},
            controls={"FrameRate": CAM_FPS},
            buffer_count=2,
        )
        picam2.configure(cfg)
        picam2.start()
        time.sleep(0.5)
        print(f"[CAM] Đã mở Camera CSI (picamera2) {CAM_WIDTH}x{CAM_HEIGHT} @ {CAM_FPS}fps.")
        return "picamera2", picam2
    except Exception as e:
        print(f"[CAM] Không dùng được picamera2 ({e}) -> Chuyển sang Webcam USB OpenCV...")
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAM_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_HEIGHT)
        cap.set(cv2.CAP_PROP_FPS, CAM_FPS)
        if not cap.isOpened():
            raise RuntimeError("Không mở được cả Camera CSI lẫn Webcam USB!")
        print("[CAM] Đã mở Webcam USB (OpenCV).")
        return "opencv", cap


def camera_ai_worker():
    """Luồng nền nhận diện chai nước (ID 43), letterbox + lọc xung đột + NMS + tiết kiệm điện."""
    try:
        ensure_model_downloaded()
        interpreter = create_tflite_interpreter(MODEL_PATH)
        input_details = interpreter.get_input_details()
        output_details = interpreter.get_output_details()
        in_h = int(input_details[0]["shape"][1])
        in_w = int(input_details[0]["shape"][2])
        in_dtype = input_details[0]["dtype"]

        cam_type, cam_obj = open_camera()
    except Exception as e:
        print(f"[LOI CAM/AI] {e} -> Xe vẫn chạy dò line + siêu âm bình thường.")
        with cam_lock:
            cam_state["error"] = str(e)[:30]
        return

    with cam_lock:
        cam_state["ready"] = True

    min_frame_dt = 1.0 / TARGET_AI_FPS if TARGET_AI_FPS > 0 else 0.0
    prev_t = time.monotonic()
    confirm_count = 0

    try:
        while not stop_event.is_set():
            loop_t0 = time.monotonic()

            with cam_lock:
                if cam_state["reset_req"]:
                    confirm_count = 0
                    cam_state["reset_req"] = False

            if cam_type == "picamera2":
                bgr = cam_obj.capture_array()
            else:
                ret, bgr = cam_obj.read()
                if not ret or bgr is None:
                    time.sleep(0.02)
                    continue

            if CAM_FLIP_180:
                bgr = cv2.rotate(bgr, cv2.ROTATE_180)

            h, w = bgr.shape[:2]
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            resized, pad_info = letterbox_image(rgb, in_w, in_h)

            if in_dtype == np.float32:
                inp = (np.expand_dims(resized, axis=0).astype(np.float32) - 127.5) / 127.5
            else:
                inp = np.expand_dims(resized, axis=0).astype(np.uint8)

            interpreter.set_tensor(input_details[0]["index"], inp)
            interpreter.invoke()
            boxes, classes, scores = parse_tflite_detections(interpreter, output_details)

            raw_bottles = []
            other_objs = []
            if boxes is not None and classes is not None and scores is not None:
                boxes = boxes.copy()
                if boxes.size > 0 and np.max(boxes) > 2.0:
                    boxes[:, [0, 2]] /= float(in_h)
                    boxes[:, [1, 3]] /= float(in_w)

                for i in range(len(scores)):
                    score = float(scores[i])
                    if score < min(BOTTLE_CONF_THRESH, OTHER_CONFLICT_THRESH):
                        continue
                    cls_id = int(round(float(classes[i])))
                    box = unletterbox_box(boxes[i], in_w, in_h, pad_info)
                    if cls_id in BOTTLE_IDS:
                        if score >= BOTTLE_CONF_THRESH:
                            raw_bottles.append((score, box))
                    elif cls_id not in BOTTLE_LIKE_IDS and score >= OTHER_CONFLICT_THRESH:
                        other_objs.append((score, cls_id, box))

            filtered_bottles = []
            for score, box in sorted(raw_bottles, key=lambda x: x[0], reverse=True):
                ymin, xmin, ymax, xmax = box
                bw = float(xmax - xmin)
                bh = float(ymax - ymin)
                if bw < 0.025 or bh < 0.05:
                    continue
                aspect_hw = (bh * h) / max(1.0, bw * w)
                if not (MIN_ASPECT_HW <= aspect_hw <= MAX_ASPECT_HW):
                    continue
                if any(
                    compute_iou(box, obox) >= CONFLICT_IOU_THRESH and osc >= score
                    for osc, _, obox in other_objs
                ):
                    continue
                if any(compute_iou(box, kb) >= NMS_IOU_THRESH for _, kb in filtered_bottles):
                    continue
                filtered_bottles.append((score, box))

            # Chọn chai nước lớn nhất nằm trong hành lang trước mặt (hoặc bất kỳ để theo dõi lúc xoay)
            best_in_zone = None
            best_any = None
            for score, box in filtered_bottles:
                ymin, xmin, ymax, xmax = box
                cx = float((xmin + xmax) * 0.5)
                bw = float(xmax - xmin)
                bh = float(ymax - ymin)
                info = {
                    "cx": cx,
                    "xmin": float(xmin),
                    "xmax": float(xmax),
                    "w": bw,
                    "h": bh,
                    "conf": score,
                }
                if best_any is None or bh > best_any["h"]:
                    best_any = info
                if BOTTLE_CENTER_MIN_X <= cx <= BOTTLE_CENTER_MAX_X:
                    if best_in_zone is None or bh > best_in_zone["h"]:
                        best_in_zone = info

            now = time.monotonic()
            fps = 1.0 / max(0.001, now - prev_t)
            prev_t = now

            if best_in_zone is not None:
                confirm_count = min(confirm_count + 1, 6)
            else:
                confirm_count = max(0, confirm_count - 1)

            chosen = best_in_zone if best_in_zone is not None else best_any
            with cam_lock:
                cam_state["fps"] = fps
                cam_state["confirm_count"] = confirm_count
                if chosen is not None:
                    cam_state["bottle_found"] = best_in_zone is not None
                    cam_state["bottle_cx"] = chosen["cx"]
                    cam_state["bottle_xmin"] = chosen["xmin"]
                    cam_state["bottle_xmax"] = chosen["xmax"]
                    cam_state["bottle_w"] = chosen["w"]
                    cam_state["bottle_h"] = chosen["h"]
                    cam_state["bottle_conf"] = chosen["conf"]
                else:
                    cam_state["bottle_found"] = False
                    cam_state["bottle_w"] = 0.0
                    cam_state["bottle_h"] = 0.0
                    cam_state["bottle_conf"] = 0.0

            sleep_s = min_frame_dt - (time.monotonic() - loop_t0)
            if sleep_s > 0:
                stop_event.wait(sleep_s)
    finally:
        if cam_type == "picamera2":
            cam_obj.stop()
        else:
            cam_obj.release()


# ==================== 8. LUỒNG OLED 1.3" NỀN ====================
def draw_oled(snap):
    if device is None:
        return
    with canvas(device) as draw:
        draw.rectangle(device.bounding_box, outline="white", fill="black")
        title = "PHAT HIEN CHAI!" if snap["bottle"] else "LINE+CAM+US 4WD"
        draw.text((6, 2), title, fill="white")
        draw.line((0, 13, 128, 13), fill="white")

        # 3 mắt dò line
        draw.rectangle((6, 17, 26, 31), outline="white", fill="white" if snap["val_l"] else "black")
        draw.text((13, 19), "L", fill="black" if snap["val_l"] else "white")

        draw.rectangle((30, 17, 50, 31), outline="white", fill="white" if snap["val_c"] else "black")
        draw.text((37, 19), "C", fill="black" if snap["val_c"] else "white")

        draw.rectangle((54, 17, 74, 31), outline="white", fill="white" if snap["val_r"] else "black")
        draw.text((61, 19), "R", fill="black" if snap["val_r"] else "white")

        # Siêu âm Trái / Phải vuông góc
        dl = f"{snap['dist_l']:.0f}" if snap["dist_l"] is not None else "--"
        dr = f"{snap['dist_r']:.0f}" if snap["dist_r"] is not None else "--"
        draw.text((78, 18), f"L:{dl}", fill="white")
        draw.text((78, 28), f"R:{dr}", fill="white")

        draw.text((6, 39), snap["status"][:20], fill="white")
        draw.text((6, 51), f"L:{snap['speed_l']:+.2f} R:{snap['speed_r']:+.2f}", fill="white")


def oled_worker():
    while not stop_event.is_set():
        with oled_lock:
            snap = dict(oled_state)
        try:
            draw_oled(snap)
        except Exception:
            pass
        stop_event.wait(OLED_INTERVAL)


# ==================== 9. VÒNG ĐIỀU KHIỂN CHÍNH (FSM 7 PHA NÉ CHAI + DÒ LINE) ====================
cam_thread = threading.Thread(target=camera_ai_worker, daemon=True)
cam_thread.start()
oled_thread = None
if device is not None:
    oled_thread = threading.Thread(target=oled_worker, daemon=True)
    oled_thread.start()

print("Khởi chạy: Dò Line 3 mắt (lio) + 2x HC-SR04 Trái/Phải (hc) + Camera AI TFLite (chai nước) + OLED...")
print("Nhấn Ctrl+C để dừng an toàn.\n")

# Các trạng thái FSM:
# FOLLOW_LINE | AVOID_CHECK | AVOID_BLOCKED
# AVOID_LEAVE_TURN -> AVOID_LEAVE_FWD -> AVOID_STRAIGHTEN -> AVOID_PASS
# -> AVOID_RETURN_TURN -> AVOID_RETURN_SEARCH -> AVOID_ALIGN -> FOLLOW_LINE
mode = "FOLLOW_LINE"
mode_start = time.monotonic()

avoid_dir = -1               # -1: né sang TRÁI, +1: né sang PHẢI
avoid_count = 0              # Đếm số chai đã né thành công (hỗ trợ né liên tiếp nhiều chai)
actual_leave_turn_t = MIN_LEAVE_TURN_TIME
straighten_dir = 1           # Hướng trả lái về song song line
straighten_dur = MIN_LEAVE_TURN_TIME * STRAIGHTEN_RATIO
return_abort_count = 0       # Đếm số lần hủy rẽ về do HC-SR04/Cam thấy vật cản chắn đường
saw_bottle_beside = False
bottle_cleared_at = None
avoid_cooldown_until = 0.0

last_dir = 0
lost_since = None
all_black_since = None

dist_l = None
dist_r = None
read_left_next = True
last_us_time = 0.0
last_print_time = 0.0

try:
    while True:
        now = time.monotonic()
        (val_l, val_c, val_r), (raw_l, raw_c, raw_r) = read_line()
        line_state = (val_l, val_c, val_r)
        any_line = (val_l == 1) or (val_c == 1) or (val_r == 1)
        use_brake = False

        # Đọc luân phiên 2 cảm biến HC-SR04 Trái / Phải vuông góc (tránh nhiễu chéo)
        if (now - last_us_time) >= US_INTERVAL:
            if read_left_next:
                dist_l = get_distance(TRIG_L, ECHO_L)
            else:
                dist_r = get_distance(TRIG_R, ECHO_R)
            read_left_next = not read_left_next
            last_us_time = now

        with cam_lock:
            cam_ready = cam_state["ready"]
            cam_err = cam_state["error"]
            bottle_found = cam_state["bottle_found"]
            bottle_cx = cam_state["bottle_cx"]
            bottle_h = cam_state["bottle_h"]
            bottle_conf = cam_state["bottle_conf"]
            bottle_confirm = cam_state["confirm_count"]
            cam_fps = cam_state["fps"]

        # Chỉ dùng Camera phía trước để kích hoạt né (vì 2 HC-SR04 gắn vuông góc 2 bên hông):
        # - Nếu thấy chai rõ (conf >= 0.48) và đủ gần -> né NGAY lập tức (không chờ khung 2 tránh hụt do rung lắc)
        # - Nếu độ tin cậy trung bình (0.35 - 0.47) -> cần xác nhận >= 2 khung
        bottle_confirmed = (bottle_conf >= BOTTLE_FAST_CONF) or (bottle_confirm >= BOTTLE_CONFIRM_FRAMES)
        bottle_too_close = (
            now >= avoid_cooldown_until
            and bottle_found
            and bottle_confirmed
            and bottle_h >= BOTTLE_TRIGGER_H_RATIO
        )

        # ==================== MÁY TRẠNG THÁI (FSM) ====================
        if mode == "FOLLOW_LINE":
            if bottle_too_close:
                stop_all()
                mode = "AVOID_CHECK"
                mode_start = now
                speed_l, speed_r = 0.0, 0.0
                use_brake = True
                status_text = "THAY CHAI->CHECK"
            else:
                # Dò line 3 mắt tiêu chuẩn (đồng bộ lio.py)
                if line_state == (0, 1, 0):
                    lost_since = None
                    all_black_since = None
                    last_dir = 0
                    speed_l, speed_r = BASE_SPEED, BASE_SPEED
                    status_text = "DI THANG"

                elif line_state == (1, 1, 0):
                    lost_since = None
                    all_black_since = None
                    last_dir = -1
                    speed_l, speed_r = DRIFT_SOFT_INNER, DRIFT_SOFT_OUTER
                    status_text = "LECH TRAI NHE"

                elif line_state == (1, 0, 0):
                    lost_since = None
                    all_black_since = None
                    last_dir = -1
                    speed_l, speed_r = DRIFT_HARD_INNER, DRIFT_HARD_OUTER
                    status_text = "VE LINE <- TRAI"

                elif line_state == (0, 1, 1):
                    lost_since = None
                    all_black_since = None
                    last_dir = 1
                    speed_l, speed_r = DRIFT_SOFT_OUTER, DRIFT_SOFT_INNER
                    status_text = "LECH PHAI NHE"

                elif line_state == (0, 0, 1):
                    lost_since = None
                    all_black_since = None
                    last_dir = 1
                    speed_l, speed_r = DRIFT_HARD_OUTER, DRIFT_HARD_INNER
                    status_text = "VE LINE -> PHAI"

                elif line_state == (1, 1, 1):
                    lost_since = None
                    if all_black_since is None:
                        all_black_since = now
                    if STOP_ON_ALL_BLACK and (now - all_black_since) >= ALL_BLACK_CONFIRM_TIME:
                        speed_l, speed_r = 0.0, 0.0
                        use_brake = True
                        status_text = "DUNG (3 MAT DEN)"
                    else:
                        speed_l, speed_r = BASE_SPEED * 0.85, BASE_SPEED * 0.85
                        status_text = "3 MAT DEN..."

                elif line_state == (1, 0, 1):
                    lost_since = None
                    all_black_since = None
                    speed_l, speed_r = BASE_SPEED * 0.85, BASE_SPEED * 0.85
                    status_text = "NHANH Y -> THANG"

                else:
                    all_black_since = None
                    if lost_since is None:
                        lost_since = now
                    if (now - lost_since) <= LOST_GRACE_TIME and last_dir != 0:
                        if last_dir < 0:
                            speed_l, speed_r = DRIFT_HARD_INNER, DRIFT_HARD_OUTER
                            status_text = "CHO BAT <- TRAI"
                        else:
                            speed_l, speed_r = DRIFT_HARD_OUTER, DRIFT_HARD_INNER
                            status_text = "CHO BAT -> PHAI"
                    else:
                        speed_l, speed_r = 0.0, 0.0
                        use_brake = True
                        status_text = "MAT LINE -> DUNG"

        elif mode == "AVOID_CHECK":
            # Đứng yên 0.15s cho hết quán tính rồi đo trung vị 2 HC-SR04 Trái & Phải
            stop_all()
            if (now - mode_start) < 0.15:
                speed_l, speed_r = 0.0, 0.0
                use_brake = True
                status_text = "PHANH KIEM TRA..."
            else:
                d_left = measure_side_median(TRIG_L, ECHO_L, samples=3)
                d_right = measure_side_median(TRIG_R, ECHO_R, samples=3)
                dist_l, dist_r = d_left, d_right

                left_clear = d_left >= SIDE_CLEAR_CM
                right_clear = d_right >= SIDE_CLEAR_CM

                if not left_clear and not right_clear:
                    mode = "AVOID_BLOCKED"
                    mode_start = time.monotonic()
                    speed_l, speed_r = 0.0, 0.0
                    use_brake = True
                    status_text = "BI CHAN 2 BEN!"
                else:
                    if left_clear and not right_clear:
                        avoid_dir = -1
                    elif right_clear and not left_clear:
                        avoid_dir = 1
                    else:
                        if abs(d_left - d_right) > 15.0:
                            avoid_dir = -1 if d_left > d_right else 1
                        else:
                            avoid_dir = -1 if bottle_cx >= 0.5 else 1

                    actual_leave_turn_t = MIN_LEAVE_TURN_TIME
                    straighten_dir = -avoid_dir
                    straighten_dur = MIN_LEAVE_TURN_TIME * STRAIGHTEN_RATIO
                    return_abort_count = 0
                    saw_bottle_beside = False
                    bottle_cleared_at = None
                    mode = "AVOID_LEAVE_TURN"
                    mode_start = time.monotonic()
                    speed_l, speed_r = turn_speeds(avoid_dir)
                    status_text = "1.RE <- TRAI" if avoid_dir < 0 else "1.RE -> PHAI"

        elif mode == "AVOID_BLOCKED":
            # Cả 2 bên hông đều vướng -> đứng chờ. Nếu chai đã được nhấc đi -> chạy tiếp FOLLOW_LINE
            speed_l, speed_r = 0.0, 0.0
            use_brake = True
            status_text = "CHO DUONG TRONG"
            if (now - mode_start) >= 0.5:
                if not bottle_found and bottle_confirm == 0:
                    mode = "FOLLOW_LINE"
                    mode_start = now
                    status_text = "CHAI DA HET->DI"
                else:
                    mode = "AVOID_CHECK"
                    mode_start = now

        elif mode == "AVOID_LEAVE_TURN":
            # PHA 1: Xoay ~45-55° sang bên trống. Kết hợp Camera: xoay ít nhất MIN_LEAVE_TURN_TIME,
            # dừng sớm khi chai đã trượt khỏi hành lang giữa hoặc chạm MAX_LEAVE_TURN_TIME.
            elapsed = now - mode_start
            bottle_still_in_front = bottle_found and (bottle_h >= BOTTLE_TRIGGER_H_RATIO * 0.7)
            if elapsed >= MAX_LEAVE_TURN_TIME or (elapsed >= MIN_LEAVE_TURN_TIME and not bottle_still_in_front):
                actual_leave_turn_t = elapsed
                mode = "AVOID_LEAVE_FWD"
                mode_start = now
                speed_l, speed_r = AVOID_SPEED, AVOID_SPEED
                status_text = "2.DI NGANG RA"
            else:
                speed_l, speed_r = turn_speeds(avoid_dir)
                status_text = "1.RE <- TRAI" if avoid_dir < 0 else "1.RE -> PHAI"

        elif mode == "AVOID_LEAVE_FWD":
            # PHA 2: Đi thẳng chéo ra ngang để thoát bề rộng chai nước + xe.
            # Nếu HC-SR04 bên hông hướng đang đi ngang thấy vật cản gần -> trả lái đi thẳng tiếp luôn!
            elapsed = now - mode_start
            side_d = dist_l if avoid_dir < 0 else dist_r
            side_blocked = (side_d is not None and side_d <= SIDE_DANGER_CM)
            if side_blocked or elapsed >= LEAVE_FWD_TIME:
                straighten_dir = -avoid_dir
                straighten_dur = actual_leave_turn_t * STRAIGHTEN_RATIO
                mode = "AVOID_STRAIGHTEN"
                mode_start = now
                speed_l, speed_r = turn_speeds(straighten_dir)
                status_text = "HC CAN->DI THANG" if side_blocked else "3.TRA LAI THANG"
            else:
                speed_l, speed_r = AVOID_SPEED, AVOID_SPEED
                status_text = "2.DI NGANG RA"

        elif mode == "AVOID_STRAIGHTEN":
            # PHA 3: Trả lái theo straighten_dir trong straighten_dur để thân xe song song lại với vạch đen
            elapsed = now - mode_start
            if elapsed >= straighten_dur:
                mode = "AVOID_PASS"
                mode_start = now
                saw_bottle_beside = False
                bottle_cleared_at = None
                speed_l, speed_r = AVOID_SPEED, AVOID_SPEED
                status_text = "4.DI THANG VUOT"
            else:
                speed_l, speed_r = turn_speeds(straighten_dir)
                status_text = "3.TRA LAI THANG"

        elif mode == "AVOID_PASS":
            # PHA 4: Chạy thẳng song song vượt qua chai nước.
            # Tận dụng HC-SR04 vuông góc ở phía bên chai (né Trái -> đọc Phải; né Phải -> đọc Trái):
            # Hễ HC-SR04 còn thấy vật cản bên hông -> tiếp tục đi thẳng!
            elapsed = now - mode_start
            speed_l, speed_r = AVOID_SPEED, AVOID_SPEED
            status_text = "4.DI THANG VUOT"

            bottle_side_d = dist_r if avoid_dir < 0 else dist_l
            still_beside = (bottle_side_d is not None and bottle_side_d <= BOTTLE_BESIDE_CM)

            if still_beside:
                saw_bottle_beside = True
                bottle_cleared_at = None
                status_text = "HC CON VAT->THANG"
            elif saw_bottle_beside and bottle_cleared_at is None:
                bottle_cleared_at = now

            tail_done = (not saw_bottle_beside) or (
                bottle_cleared_at is not None and (now - bottle_cleared_at) >= TAIL_CLEAR_TIME
            )
            if elapsed >= MAX_PASS_TIME or (elapsed >= MIN_PASS_TIME and not still_beside and tail_done):
                mode = "AVOID_RETURN_TURN"
                mode_start = now
                speed_l, speed_r = turn_speeds(-avoid_dir)
                status_text = "5.RE VE LINE"

        elif mode == "AVOID_RETURN_TURN":
            # PHA 5: Xoay hướng quay ngược vào đường chính (-avoid_dir).
            # Nếu HC-SR04 phía về line (hoặc Camera) thấy vật cản -> hủy rẽ, trả lái đi thẳng tiếp!
            elapsed = now - mode_start
            return_side_d = dist_r if avoid_dir < 0 else dist_l
            return_blocked = (
                return_abort_count < 3
                and (
                    (return_side_d is not None and return_side_d <= RETURN_BLOCK_CM)
                    or (bottle_found and bottle_h >= BOTTLE_TRIGGER_H_RATIO)
                )
            )
            if return_blocked:
                return_abort_count += 1
                straighten_dir = avoid_dir
                straighten_dur = max(0.10, elapsed * STRAIGHTEN_RATIO)
                mode = "AVOID_STRAIGHTEN"
                mode_start = now
                speed_l, speed_r = turn_speeds(straighten_dir)
                status_text = "HC CHAN->DI THANG"
            elif val_c == 1 and elapsed >= 0.18:
                mode = "AVOID_ALIGN_STEP"
                mode_start = now
                speed_l, speed_r = AVOID_SEARCH_SPEED, AVOID_SEARCH_SPEED
                status_text = "7A.NHICH VAO LINE"
            elif elapsed >= RETURN_TURN_TIME:
                mode = "AVOID_RETURN_SEARCH"
                mode_start = now
                speed_l, speed_r = AVOID_SEARCH_SPEED, AVOID_SEARCH_SPEED
                status_text = "6.DI NGANG VE"
            else:
                speed_l, speed_r = turn_speeds(-avoid_dir)
                status_text = "5.RE VE LINE"

        elif mode == "AVOID_RETURN_SEARCH":
            # PHA 6: Đi ngang tiến vào đường chính cho đến khi MẮT GIỮA (val_c == 1) bắt được vạch đen.
            # Nếu trong lúc đi ngang về mà HC-SR04 (hoặc Camera) phát hiện vật cản -> trả lái đi thẳng tiếp!
            elapsed = now - mode_start
            return_side_d = dist_r if avoid_dir < 0 else dist_l
            return_blocked = (
                return_abort_count < 3
                and (
                    (return_side_d is not None and return_side_d <= RETURN_BLOCK_CM)
                    or (bottle_found and bottle_h >= BOTTLE_TRIGGER_H_RATIO)
                )
            )
            if val_c == 1:
                mode = "AVOID_ALIGN_STEP"
                mode_start = now
                speed_l, speed_r = AVOID_SEARCH_SPEED, AVOID_SEARCH_SPEED
                status_text = "7A.NHICH VAO LINE"
            elif return_blocked:
                return_abort_count += 1
                straighten_dir = avoid_dir
                straighten_dur = RETURN_TURN_TIME * STRAIGHTEN_RATIO
                mode = "AVOID_STRAIGHTEN"
                mode_start = now
                speed_l, speed_r = turn_speeds(straighten_dir)
                status_text = "HC CHAN->DI THANG"
            elif elapsed < MAX_RETURN_SEARCH_TIME:
                speed_l, speed_r = AVOID_SEARCH_SPEED, AVOID_SEARCH_SPEED
                status_text = "6.DI NGANG VE"
            else:
                speed_l, speed_r = 0.0, 0.0
                use_brake = True
                status_text = "KO THAY LINE->DUNG"

        elif mode == "AVOID_ALIGN_STEP":
            # PHA 7A: Khi mắt giữa (C) vừa chạm vạch -> tiến nhích ngắn đưa tâm thân xe vào đúng đường line
            elapsed = now - mode_start
            if elapsed >= ALIGN_STEP_FWD_TIME:
                mode = "AVOID_ALIGN_PIVOT"
                mode_start = now
                speed_l, speed_r = turn_speeds(avoid_dir, outer=ALIGN_PIVOT_SPEED, inner=-ALIGN_PIVOT_SPEED)
                status_text = "7B.XOAY DUNG HUONG"
            else:
                speed_l, speed_r = AVOID_SEARCH_SPEED, AVOID_SEARCH_SPEED
                status_text = "7A.NHICH VAO LINE"

        elif mode == "AVOID_ALIGN_PIVOT":
            # PHA 7B: Xoay tại chỗ về đúng hướng line cho đến khi MẮT GIỮA (val_c == 1) quét trúng lại vạch đen
            elapsed = now - mode_start
            if elapsed >= MAX_ALIGN_PIVOT_TIME or (elapsed >= MIN_ALIGN_PIVOT_TIME and val_c == 1):
                avoid_count += 1
                mode = "FOLLOW_LINE"
                mode_start = now
                lost_since = None
                all_black_since = None
                last_dir = -avoid_dir
                avoid_cooldown_until = now + AVOID_COOLDOWN
                # Xóa sạch trạng thái chai cũ để nhận ngay chai mới (chai #2, #3...) ở khung hình tiếp theo
                with cam_lock:
                    cam_state["reset_req"] = True
                    cam_state["confirm_count"] = 0
                    cam_state["bottle_found"] = False
                    cam_state["bottle_conf"] = 0.0
                    cam_state["bottle_h"] = 0.0
                speed_l, speed_r = BASE_SPEED, BASE_SPEED
                status_text = f"XONG CHAI #{avoid_count}!"
            else:
                speed_l, speed_r = turn_speeds(avoid_dir, outer=ALIGN_PIVOT_SPEED, inner=-ALIGN_PIVOT_SPEED)
                status_text = "7B.XOAY DUNG HUONG"

        set_motors(speed_l, speed_r, brake=use_brake)

        with oled_lock:
            oled_state["val_l"] = val_l
            oled_state["val_c"] = val_c
            oled_state["val_r"] = val_r
            oled_state["dist_l"] = dist_l
            oled_state["dist_r"] = dist_r
            oled_state["bottle"] = bottle_found
            oled_state["status"] = status_text
            oled_state["speed_l"] = speed_l
            oled_state["speed_r"] = speed_r

        if (now - last_print_time) >= PRINT_INTERVAL:
            dl_s = f"{dist_l:5.1f}" if dist_l is not None else "  ---"
            dr_s = f"{dist_r:5.1f}" if dist_r is not None else "  ---"
            if cam_err:
                cam_s = f"ERR:{cam_err[:12]}"
            elif not cam_ready:
                cam_s = "DANG MO CAM..."
            else:
                b_s = f"CHAI({bottle_conf:.2f},h={bottle_h:.2f})" if bottle_found else "khong"
                cam_s = f"({cam_fps:3.1f}fps):{b_s}"
            print(
                f"[{mode:19s}] L:{val_l}{val_c}{val_r} | US L:{dl_s} R:{dr_s}cm | "
                f"CAM{cam_s:26s} | {status_text:17s}  ",
                end="\r",
            )
            last_print_time = now

        time.sleep(LOOP_DELAY)

except KeyboardInterrupt:
    print("\nĐã dừng chương trình né chai nước & dò line.")

finally:
    stop_event.set()
    cam_thread.join(timeout=1.0)
    if oled_thread is not None:
        oled_thread.join(timeout=0.5)
    stop_all()
    time.sleep(0.05)
    release_motors()
    if device is not None:
        try:
            device.clear()
        except Exception:
            pass
    print("Đã dừng 4 động cơ, đóng camera, tắt OLED và giải phóng GPIO an toàn.")
