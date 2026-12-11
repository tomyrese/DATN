"""
ROBOT 4WD DÒ LINE 3 MẮT + CAMERA PI (TFLite EfficientDet-Lite0 INT8) + 2x HC-SR04 + OLED 1.3"
Chức năng:
  1. Dò line đen 3 mắt mượt (chống nhiễu đa số 5 mẫu, không xoay 360°).
  2. Nhận diện chai nước (class 'bottle') siêu nhẹ bằng TFLite INT8 (~4.4 MB, 15-25 FPS trên Pi 4).
     Hỗ trợ tự động cả Camera CSI (picamera2) lẫn Webcam USB (OpenCV).
  3. Khi phát hiện chai nước phía trước:
     - Dùng 2 cảm biến siêu âm HC-SR04 Trái & Phải quan sát xem bên nào trống vật cản.
     - Tính toán độ rộng cua né & quãng đường vượt theo kích thước chai nước (bbox + kích thước xe).
     - Rời line sang bên trống -> Chạy song song vượt qua chai -> Quay lại bắt đúng line chính.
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

# ==================== 1. CẤU HÌNH MODEL AI NHẸ NHẤT (TFLite INT8) ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(BASE_DIR, "models")
MODEL_PATH = os.path.join(MODEL_DIR, "efficientdet_lite0_rpi.tflite")
MODEL_URL = (
    "https://storage.googleapis.com/download.tensorflow.org/models/tflite/"
    "task_library/object_detection/rpi/lite-model_efficientdet_lite0_detection_metadata_1.tflite"
)

# Hỗ trợ cả COCO 90-class (43/44) lẫn 80-class (39)
BOTTLE_CLASS_IDS = {39, 43, 44}
BOTTLE_CONF_THRESH = 0.35        # Ngưỡng tin cậy nhận diện chai nước
BOTTLE_TRIGGER_H_RATIO = 0.24    # Chai chiếm >= 24% chiều cao ảnh -> đã đủ gần (~30-40cm) để bắt đầu né
BOTTLE_CENTER_MIN_X = 0.22       # Vùng hành lang trước mặt xe (22% -> 78% bề ngang ảnh)
BOTTLE_CENTER_MAX_X = 0.78
BOTTLE_CONFIRM_FRAMES = 2        # Thấy chai liên tục >= 2 khung hình mới kích hoạt né (chống nhiễu)

CAM_WIDTH = 320
CAM_HEIGHT = 240

# ==================== 2. CẤU HÌNH DÒ LINE 3 MẮT & TỐC ĐỘ 4WD ====================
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
LOST_GRACE_TIME = 0.35           # Chờ ngắn chống lọt khe rồi dừng an toàn (không xoay 360°)

STOP_ON_ALL_BLACK = True
ALL_BLACK_CONFIRM_TIME = 0.30

# ==================== 3. CẤU HÌNH SIÊU ÂM HC-SR04 & QUỸ ĐẠO NÉ CHAI NƯỚC ====================
SIDE_CLEAR_CM = 28.0             # Khoảng trống tối thiểu (cm) bên Trái/Phải để được phép né sang bên đó
FRONT_CLOSE_CM = 25.0            # Nếu siêu âm thấy vật gần <= 25cm kết hợp cam -> né ngay
US_INTERVAL = 0.05               # Luân phiên đo Trái/Phải mỗi 50ms tránh nhiễu chéo

# Thông số vật lý (cm) để tự tính thời gian rời line -> vượt chai -> quay lại line
ROBOT_WIDTH_CM = 19.0            # Bề rộng xe 4WD
ROBOT_LENGTH_CM = 22.0           # Chiều dài xe 4WD
BOTTLE_BASE_WIDTH_CM = 7.5       # Đường kính chuẩn chai nước 500ml (~7-8cm)
AVOID_SPEED = 0.26               # Tốc độ chạy thẳng vượt chai
AVOID_TURN_OUTER = 0.30          # Bánh ngoài khi bẻ lái rời/về line
AVOID_TURN_INNER = 0.0           # Bánh trong thả trôi (êm, không xoay tròn tại chỗ)

# Thời gian cơ sở cho chai nước 500ml (~7.5cm) ở tốc độ 0.26 - 0.30 (tự co giãn theo độ rộng chai)
BASE_LEAVE_TIME = 0.72           # Thời gian rẽ rời line để lệch ngang ~22-25cm (né đủ bề rộng xe + chai)
BASE_PASS_TIME = 1.05            # Thời gian chạy song song vượt hết thân chai (~40cm)
BASE_RETURN_TIME = 0.78          # Thời gian bẻ lái quay ngược về đường chính
MAX_RETURN_SEARCH_TIME = 2.6     # Giới hạn tối đa lúc quay về tìm lại line
ALIGN_TIME = 0.32                # Chỉnh thẳng đầu xe khi vừa chạm lại vạch đen

LOOP_DELAY = 0.005               # ~200 Hz vòng điều khiển
PRINT_INTERVAL = 0.10
OLED_INTERVAL = 0.15

# ==================== 4. CẤU HÌNH CHÂN GPIO (ĐỒNG BỘ SCHEMATIC 2 LỚP) ====================
# Dò line 3 mắt
LINE_L = DigitalInputDevice(10, pull_up=None, active_state=True)  # Pin 19
LINE_C = DigitalInputDevice(9, pull_up=None, active_state=True)   # Pin 21
LINE_R = DigitalInputDevice(11, pull_up=None, active_state=True)  # Pin 23

# Cảm biến siêu âm Trái (U_US1) & Phải (U_US2)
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

# Màn hình OLED 1.3" SH1106 trên I2C Port 1
serial = i2c(port=1, address=0x3C)
device = sh1106(serial, width=128, height=64)

# ==================== 5. TRẠNG THÁI CHIA SẺ ĐA LUỒNG ====================
stop_event = threading.Event()
cam_lock = threading.Lock()
oled_lock = threading.Lock()

cam_state = {
    "ready": False,
    "bottle_found": False,
    "bottle_cx": 0.5,        # Tâm ngang chai (0.0 = mép trái, 1.0 = mép phải)
    "bottle_w": 0.0,         # Tỉ lệ bề rộng chai / khung ảnh
    "bottle_h": 0.0,         # Tỉ lệ chiều cao chai / khung ảnh
    "bottle_conf": 0.0,
    "fps": 0.0,
    "confirm_count": 0,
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


def get_distance(trig_dev, echo_dev, timeout_s=0.016):
    """Đo khoảng cách HC-SR04 (cm). Trả về None nếu vượt tầm hoặc timeout."""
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
    """Đo trung vị 3 lần khi đứng kiểm tra 2 bên trái/phải để chọn hướng né chính xác."""
    vals = []
    for _ in range(samples):
        d = get_distance(trig_dev, echo_dev)
        if d is not None:
            vals.append(d)
        time.sleep(0.025)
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


# ==================== 7. LUỒNG CAMERA + AI NHẸ NHẤT (TFLite INT8) ====================
def ensure_model_downloaded():
    os.makedirs(MODEL_DIR, exist_ok=True)
    if not os.path.exists(MODEL_PATH):
        print(f"[AI] Đang tải model nhẹ EfficientDet-Lite0 INT8 (~4.4MB) về {MODEL_PATH}...")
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

    interpreter = Interpreter(model_path=model_path, num_threads=3)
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
    """Tự động map & giải lượng tử 4 tensor đầu ra (boxes, classes, scores, count) của TFLite."""
    boxes = classes = scores = None
    candidates_1d = []

    for det in output_details:
        flat = get_dequant_tensor(interpreter, det)
        name = det.get("name", "").lower()

        if flat.ndim == 2 and flat.shape[-1] == 4:
            boxes = flat
        elif flat.ndim == 0 or flat.size == 1:
            continue
        elif flat.ndim == 1:
            if "score" in name or name.endswith(":1"):
                scores = flat
            elif "class" in name or "categor" in name or name.endswith(":2"):
                classes = flat
            else:
                candidates_1d.append(flat)

    if (scores is None or classes is None) and len(candidates_1d) >= 2:
        c0, c1 = candidates_1d[0], candidates_1d[1]
        c0_is_int = bool(np.allclose(c0, np.round(c0), atol=1e-4))
        c1_is_int = bool(np.allclose(c1, np.round(c1), atol=1e-4))
        if c0_is_int and not c1_is_int:
            classes, scores = c0, c1
        elif c1_is_int and not c0_is_int:
            scores, classes = c0, c1
        elif np.max(c0) <= 1.01 and np.max(c1) > 1.01:
            scores, classes = c0, c1
        else:
            classes, scores = c0, c1

    return boxes, classes, scores


def open_camera():
    """Ưu tiên Camera CSI (picamera2), tự fallback sang Webcam USB (OpenCV)."""
    try:
        from picamera2 import Picamera2

        picam2 = Picamera2()
        cfg = picam2.create_preview_configuration(
            main={"size": (CAM_WIDTH, CAM_HEIGHT), "format": "RGB888"}
        )
        picam2.configure(cfg)
        picam2.start()
        time.sleep(0.5)
        print("[CAM] Đã mở Camera CSI (picamera2).")
        return "picamera2", picam2
    except Exception as e:
        print(f"[CAM] Không dùng được picamera2 ({e}) -> Chuyển sang Webcam USB OpenCV...")
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAM_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_HEIGHT)
        if not cap.isOpened():
            raise RuntimeError("Không mở được cả Camera CSI lẫn Webcam USB!")
        print("[CAM] Đã mở Webcam USB (OpenCV).")
        return "opencv", cap


def camera_ai_worker():
    """Luồng nền nhận diện chai nước bằng EfficientDet-Lite0 INT8 (không làm trễ vòng dò line)."""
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
        return

    with cam_lock:
        cam_state["ready"] = True

    prev_t = time.monotonic()
    confirm_count = 0

    try:
        while not stop_event.is_set():
            if cam_type == "picamera2":
                # picamera2 'RGB888' xuất thứ tự BGR -> đổi sang RGB cho TFLite
                bgr = cam_obj.capture_array()
                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            else:
                ret, bgr = cam_obj.read()
                if not ret or bgr is None:
                    time.sleep(0.02)
                    continue
                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

            resized = cv2.resize(rgb, (in_w, in_h))
            if in_dtype == np.float32:
                inp = (np.expand_dims(resized, axis=0).astype(np.float32) - 127.5) / 127.5
            else:
                inp = np.expand_dims(resized, axis=0).astype(np.uint8)

            interpreter.set_tensor(input_details[0]["index"], inp)
            interpreter.invoke()
            boxes, classes, scores = parse_tflite_detections(interpreter, output_details)

            best_bottle = None
            if boxes is not None and classes is not None and scores is not None:
                if boxes.size > 0 and np.max(boxes) > 2.0:
                    boxes = boxes / float(in_w)
                for i in range(len(scores)):
                    score = float(scores[i])
                    cls_id = int(round(float(classes[i])))
                    if cls_id in BOTTLE_CLASS_IDS and score >= BOTTLE_CONF_THRESH:
                        ymin, xmin, ymax, xmax = boxes[i]
                        cx = float((xmin + xmax) * 0.5)
                        bw = float(max(0.0, xmax - xmin))
                        bh = float(max(0.0, ymax - ymin))
                        # Chỉ quan tâm chai nước nằm trong hành lang trước mũi xe
                        if BOTTLE_CENTER_MIN_X <= cx <= BOTTLE_CENTER_MAX_X:
                            if best_bottle is None or bh > best_bottle["h"]:
                                best_bottle = {"cx": cx, "w": bw, "h": bh, "conf": score}

            now = time.monotonic()
            fps = 1.0 / max(0.001, now - prev_t)
            prev_t = now

            if best_bottle is not None:
                confirm_count = min(confirm_count + 1, 10)
            else:
                confirm_count = max(0, confirm_count - 1)

            with cam_lock:
                cam_state["fps"] = fps
                cam_state["confirm_count"] = confirm_count
                if best_bottle is not None:
                    cam_state["bottle_found"] = True
                    cam_state["bottle_cx"] = best_bottle["cx"]
                    cam_state["bottle_w"] = best_bottle["w"]
                    cam_state["bottle_h"] = best_bottle["h"]
                    cam_state["bottle_conf"] = best_bottle["conf"]
                else:
                    cam_state["bottle_found"] = False
                    cam_state["bottle_w"] = 0.0
                    cam_state["bottle_h"] = 0.0
                    cam_state["bottle_conf"] = 0.0
    finally:
        if cam_type == "picamera2":
            cam_obj.stop()
        else:
            cam_obj.release()


# ==================== 8. LUỒNG OLED 1.3" NỀN ====================
def draw_oled(snap):
    with canvas(device) as draw:
        draw.rectangle(device.bounding_box, outline="white", fill="black")
        title = "CHAI NUOC!" if snap["bottle"] else "LINE+CAM+US 4WD"
        draw.text((6, 2), title, fill="white")
        draw.line((0, 13, 128, 13), fill="white")

        # 3 mắt dò line
        draw.rectangle((6, 17, 26, 31), outline="white", fill="white" if snap["val_l"] else "black")
        draw.text((13, 19), "L", fill="black" if snap["val_l"] else "white")

        draw.rectangle((30, 17, 50, 31), outline="white", fill="white" if snap["val_c"] else "black")
        draw.text((37, 19), "C", fill="black" if snap["val_c"] else "white")

        draw.rectangle((54, 17, 74, 31), outline="white", fill="white" if snap["val_r"] else "black")
        draw.text((61, 19), "R", fill="black" if snap["val_r"] else "white")

        # Siêu âm Trái / Phải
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


# ==================== 9. TÍNH TOÁN QUỸ ĐẠO NÉ THEO KÍCH THƯỚC CHAI NƯỚC ====================
def compute_bottle_avoid_profile(bottle_w_ratio):
    """
    Tính hệ số co giãn quỹ đạo né (scale) dựa trên kích thước chai nước:
      - Chai 500ml (~7.5cm, w_ratio ~0.12-0.18) -> scale = 1.0
      - Chai lớn 1.5L (~10cm, w_ratio ~0.25-0.35) -> scale tự tăng tới 1.35
    Đảm bảo xe rời line đủ khoảng trống = (ROBOT_WIDTH_CM/2 + bottle_w/2 + lề an toàn)
    và đi vượt hết thân chai + chiều dài xe trước khi quay lại line chính.
    """
    est_bottle_cm = clamp(BOTTLE_BASE_WIDTH_CM * (bottle_w_ratio / 0.15), 6.5, 14.0)
    lateral_need_cm = (ROBOT_WIDTH_CM * 0.5) + (est_bottle_cm * 0.5) + 9.0
    base_lateral_cm = (ROBOT_WIDTH_CM * 0.5) + (BOTTLE_BASE_WIDTH_CM * 0.5) + 9.0
    scale = clamp(lateral_need_cm / base_lateral_cm, 0.95, 1.38)

    leave_t = BASE_LEAVE_TIME * scale
    pass_t = BASE_PASS_TIME * scale
    return_t = BASE_RETURN_TIME * scale
    return leave_t, pass_t, return_t, est_bottle_cm


# ==================== 10. VÒNG ĐIỀU KHIỂN CHÍNH (LINE + CAM + HC-SR04) ====================
cam_thread = threading.Thread(target=camera_ai_worker, daemon=True)
oled_thread = threading.Thread(target=oled_worker, daemon=True)
cam_thread.start()
oled_thread.start()

print("Khởi chạy: Dò Line 3 mắt + Camera TFLite (né chai nước) + 2x HC-SR04 + OLED...")
print("Nhấn Ctrl+C để dừng an toàn.\n")

# Trạng thái FSM
mode = "FOLLOW_LINE"   # FOLLOW_LINE | AVOID_CHECK | AVOID_BLOCKED | AVOID_LEAVE | AVOID_PASS | AVOID_RETURN | AVOID_ALIGN
mode_start = time.monotonic()

avoid_dir = -1         # -1: né sang TRÁI, +1: né sang PHẢI
leave_dur = BASE_LEAVE_TIME
pass_dur = BASE_PASS_TIME
return_dur = BASE_RETURN_TIME
est_bottle_cm = BOTTLE_BASE_WIDTH_CM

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

        # Đọc luân phiên 2 cảm biến siêu âm Trái / Phải theo chu kỳ 50ms
        if (now - last_us_time) >= US_INTERVAL:
            if read_left_next:
                dist_l = get_distance(TRIG_L, ECHO_L)
            else:
                dist_r = get_distance(TRIG_R, ECHO_R)
            read_left_next = not read_left_next
            last_us_time = now

        # Lấy ảnh chụp trạng thái từ luồng Camera AI
        with cam_lock:
            bottle_found = cam_state["bottle_found"]
            bottle_cx = cam_state["bottle_cx"]
            bottle_w = cam_state["bottle_w"]
            bottle_h = cam_state["bottle_h"]
            bottle_conf = cam_state["bottle_conf"]
            bottle_confirm = cam_state["confirm_count"]
            cam_fps = cam_state["fps"]

        # Điều kiện phát hiện chai nước đủ gần cần né:
        #   - Cam xác nhận 'bottle' >= 2 khung hình liên tiếp VÀ
        #   - Chai đủ lớn trên ảnh (>= 24% chiều cao) HOẶC siêu âm thấy vật gần <= 25cm
        us_front_close = (
            (dist_l is not None and dist_l <= FRONT_CLOSE_CM)
            or (dist_r is not None and dist_r <= FRONT_CLOSE_CM)
        )
        bottle_too_close = (
            bottle_found
            and bottle_confirm >= BOTTLE_CONFIRM_FRAMES
            and (bottle_h >= BOTTLE_TRIGGER_H_RATIO or us_front_close)
        )

        # ==================== MÁY TRẠNG THÁI (FSM) ====================
        if mode == "FOLLOW_LINE":
            if bottle_too_close:
                # Dừng lại 0.25s để đo siêu âm 2 bên chọn hướng né an toàn nhất
                stop_all()
                leave_dur, pass_dur, return_dur, est_bottle_cm = compute_bottle_avoid_profile(bottle_w)
                mode = "AVOID_CHECK"
                mode_start = now
                speed_l, speed_r = 0.0, 0.0
                use_brake = True
                status_text = f"CHAI {est_bottle_cm:.0f}cm->CHECK"
            else:
                # Chạy dò line 3 mắt tiêu chuẩn (tịnh tiến lệch mượt, không xoay 360°)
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
            # Đứng yên đo chính xác 2 cảm biến HC-SR04 Trái & Phải xem bên nào trống vật cản
            stop_all()
            d_left = measure_side_median(TRIG_L, ECHO_L, samples=3)
            d_right = measure_side_median(TRIG_R, ECHO_R, samples=3)
            dist_l, dist_r = d_left, d_right

            left_clear = d_left >= SIDE_CLEAR_CM
            right_clear = d_right >= SIDE_CLEAR_CM

            if not left_clear and not right_clear:
                mode = "AVOID_BLOCKED"
                mode_start = now
                speed_l, speed_r = 0.0, 0.0
                use_brake = True
                status_text = "BI CHAN 2 BEN!"
            else:
                if left_clear and not right_clear:
                    avoid_dir = -1  # Trái trống, phải vướng -> né sang Trái
                elif right_clear and not left_clear:
                    avoid_dir = 1   # Phải trống, trái vướng -> né sang Phải
                else:
                    # Cả 2 bên đều trống: ưu tiên bên thoáng hơn; nếu tương đương thì né ngược phía chai lệch
                    if abs(d_left - d_right) > 12.0:
                        avoid_dir = -1 if d_left > d_right else 1
                    else:
                        avoid_dir = -1 if bottle_cx >= 0.5 else 1

                mode = "AVOID_LEAVE"
                mode_start = time.monotonic()
                speed_l, speed_r = 0.0, 0.0
                status_text = "NE <- TRAI" if avoid_dir < 0 else "NE -> PHAI"

        elif mode == "AVOID_BLOCKED":
            # Cả 2 bên đều có vật cản -> đứng chờ an toàn, cứ 0.5s đo lại 1 lần
            speed_l, speed_r = 0.0, 0.0
            use_brake = True
            status_text = "CHO DUONG TRONG"
            if (now - mode_start) >= 0.5:
                mode = "AVOID_CHECK"
                mode_start = now

        elif mode == "AVOID_LEAVE":
            # GĐ1: Rời khỏi line sang bên trống (avoid_dir) đủ khoảng rộng của chai nước + xe
            elapsed = now - mode_start
            # Kiểm tra an toàn siêu âm bên đang né: nếu bất ngờ có vật sát <= 14cm thì dừng kiểm tra lại
            side_d = dist_l if avoid_dir < 0 else dist_r
            if side_d is not None and side_d <= 14.0:
                mode = "AVOID_BLOCKED"
                mode_start = now
                speed_l, speed_r = 0.0, 0.0
                use_brake = True
                status_text = "VAT CAN BEN HONG!"
            elif elapsed < leave_dur:
                if avoid_dir < 0:
                    speed_l, speed_r = AVOID_TURN_INNER, AVOID_TURN_OUTER
                    status_text = "ROI LINE <- TRAI"
                else:
                    speed_l, speed_r = AVOID_TURN_OUTER, AVOID_TURN_INNER
                    status_text = "ROI LINE -> PHAI"
            else:
                mode = "AVOID_PASS"
                mode_start = now
                speed_l, speed_r = AVOID_SPEED, AVOID_SPEED
                status_text = "VUOT CHAI NUOC"

        elif mode == "AVOID_PASS":
            # GĐ2: Chạy thẳng song song vượt qua hết thân chai nước
            elapsed = now - mode_start
            speed_l, speed_r = AVOID_SPEED, AVOID_SPEED
            status_text = "VUOT CHAI NUOC"

            # Nếu phía bên đối diện (phía chai nước) siêu âm vẫn thấy vật rất gần -> cộng thêm chút thời gian vượt
            bottle_side_d = dist_r if avoid_dir < 0 else dist_l
            still_beside_bottle = (bottle_side_d is not None and bottle_side_d <= 18.0)

            if elapsed >= pass_dur and (not still_beside_bottle or elapsed >= pass_dur + 0.55):
                mode = "AVOID_RETURN"
                mode_start = now

        elif mode == "AVOID_RETURN":
            # GĐ3: Bẻ lái quay trở lại đường chính (-avoid_dir) cho đến khi 3 mắt bắt lại vạch đen
            elapsed = now - mode_start
            if any_line and elapsed >= 0.20:
                # Đã chạm lại vạch đen! Chuyển sang căn thẳng đầu xe về lại hướng đi chính
                mode = "AVOID_ALIGN"
                mode_start = now
                speed_l, speed_r = BASE_SPEED * 0.7, BASE_SPEED * 0.7
                status_text = "DA BAT LAI LINE!"
            elif elapsed < return_dur:
                if avoid_dir < 0:
                    # Đã né trái -> giờ bẻ phải quay về line
                    speed_l, speed_r = AVOID_TURN_OUTER, AVOID_TURN_INNER
                    status_text = "VE LINE -> PHAI"
                else:
                    # Đã né phải -> giờ bẻ trái quay về line
                    speed_l, speed_r = AVOID_TURN_INNER, AVOID_TURN_OUTER
                    status_text = "VE LINE <- TRAI"
            elif elapsed < MAX_RETURN_SEARCH_TIME:
                # Đã bẻ xong góc quay về -> tiến chéo chậm vào đường chính để 3 mắt đón line
                speed_l, speed_r = AVOID_SPEED * 0.85, AVOID_SPEED * 0.85
                status_text = "TIEN DON LINE..."
            else:
                # Quá thời gian quay về vẫn chưa thấy vạch -> dừng an toàn
                speed_l, speed_r = 0.0, 0.0
                use_brake = True
                status_text = "KO THAY LINE->DUNG"

        elif mode == "AVOID_ALIGN":
            # GĐ4: Nắn đầu xe thẳng lại theo chiều chạy cũ rồi trả về chế độ dò line
            elapsed = now - mode_start
            if line_state == (0, 1, 0) or elapsed >= ALIGN_TIME:
                mode = "FOLLOW_LINE"
                lost_since = None
                all_black_since = None
                last_dir = 0
                speed_l, speed_r = BASE_SPEED, BASE_SPEED
                status_text = "HOAN TAT NE CHAI"
            else:
                # Nắn ngược nhẹ về hướng thẳng dọc theo line
                if avoid_dir < 0:
                    speed_l, speed_r = DRIFT_SOFT_INNER, DRIFT_SOFT_OUTER
                else:
                    speed_l, speed_r = DRIFT_SOFT_OUTER, DRIFT_SOFT_INNER
                status_text = "CAN THANG LINE"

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
            b_s = f"CHAI({bottle_conf:.2f},h={bottle_h:.2f})" if bottle_found else "khong"
            print(
                f"[{mode:12s}] LINE:{val_l}{val_c}{val_r} | US L:{dl_s} R:{dr_s}cm | "
                f"CAM({cam_fps:4.1f}fps):{b_s:20s} | {status_text:18s}   ",
                end="\r",
            )
            last_print_time = now

        time.sleep(LOOP_DELAY)

except KeyboardInterrupt:
    print("\nĐã dừng chương trình né chai nước & dò line.")

finally:
    stop_event.set()
    cam_thread.join(timeout=1.0)
    oled_thread.join(timeout=0.5)
    stop_all()
    time.sleep(0.05)
    release_motors()
    device.clear()
    print("Đã dừng 4 động cơ, đóng camera, tắt OLED và giải phóng GPIO an toàn.")
