import threading
import time
from gpiozero import DigitalInputDevice, DigitalOutputDevice, PWMOutputDevice
from luma.core.interface.serial import i2c
from luma.core.render import canvas
from luma.oled.device import sh1106

# ==================== 1. CẤU HÌNH CẢM BIẾN 3 MẮT & TỐC ĐỘ 4WD ====================
# True  -> Cảm biến xuất 0 (LOW) khi gặp VẠCH ĐEN, 1 (HIGH) trên nền trắng
# False -> Cảm biến xuất 1 (HIGH) khi gặp VẠCH ĐEN, 0 (LOW) trên nền trắng
BLACK_IS_LOW = True

# Đặt True nếu lắp ngược thanh cảm biến 3 mắt (mắt Trái/Phải bị đảo nhau)
SWAP_LR = False

# Lọc nhiễu phần mềm cho cảm biến TCRT5000 (lấy mẫu nhiều lần bầu chọn đa số)
SENSOR_SAMPLES = 5          # Đọc 5 lần mỗi chu kỳ, >= 3 lần đen mới tính là đen
SENSOR_SAMPLE_DELAY = 0.0002

PWM_FREQ = 1000
BASE_SPEED = 0.22           # Tốc độ đi thẳng đúng tâm line (tăng nhẹ cho chạy mượt)

# Di chuyển lệch hướng Trái / Phải mượt về lại đường chính (KHÔNG đảo chiều bánh, KHÔNG xoay 360°)
DRIFT_SOFT_OUTER = 0.23     # Lệch nhẹ (1,1,0) / (0,1,1): bánh ngoài tiến nhỉnh hơn
DRIFT_SOFT_INNER = 0.13     # Bánh trong vẫn tiến chậm -> xe tịnh tiến lệch về tâm line
DRIFT_HARD_OUTER = 0.24     # Mắt giữa mất line, mắt Trái (1,0,0) hoặc Phải (0,0,1) thấy -> kéo về đường chính
DRIFT_HARD_INNER = 0.0      # Thả trôi bánh trong (KHÔNG lùi bánh để tránh quay tròn tại chỗ)

# Khi mất line (0, 0, 0): giữ hướng tịnh tiến về tâm tối đa 0.35s để qua khe giữa 2 mắt, sau đó DỪNG HẲN (không xoay 360°)
LOST_GRACE_TIME = 0.35

# Xử lý gặp cả 3 mắt đen (1, 1, 1)
STOP_ON_ALL_BLACK = True
ALL_BLACK_CONFIRM_TIME = 0.30  # Phải thấy (1,1,1) liên tục 0.30s mới dừng

LOOP_DELAY = 0.005          # ~200 Hz vòng điều khiển động cơ
PRINT_INTERVAL = 0.08       # In terminal mỗi 80ms
OLED_INTERVAL = 0.15        # Cập nhật OLED trên luồng nền mỗi 150ms

# ==================== 2. CẤU HÌNH DÒ LINE 3 MẮT (BCM) ====================
LINE_L = DigitalInputDevice(10, pull_up=None, active_state=True)  # Pin 19
LINE_C = DigitalInputDevice(9, pull_up=None, active_state=True)   # Pin 21
LINE_R = DigitalInputDevice(11, pull_up=None, active_state=True)  # Pin 23

# ==================== 3. CẤU HÌNH 2 DRIVER TB6612 (ĐÃ ĐẢO CHIỀU BÁNH PHẢI) ====================
# TB6612 TRÁI (U_TB1)
PWMA_L = PWMOutputDevice(13, frequency=PWM_FREQ)  # Pin 33
AIN2_L = DigitalOutputDevice(19)                  # Pin 35
AIN1_L = DigitalOutputDevice(26)                  # Pin 37

# TB6612 PHẢI (U_TB2) - Đã đảo chân giống 4b.py để tiến cùng chiều với 2 bánh trái
PWMA_R = PWMOutputDevice(12, frequency=PWM_FREQ)  # Pin 32
AIN2_R = DigitalOutputDevice(16)                  # Pin 36 (đảo từ Pin 38)
AIN1_R = DigitalOutputDevice(20)                  # Pin 38 (đảo từ Pin 36)

# ==================== 4. CẤU HÌNH MÀN HÌNH OLED 1.3" ====================
serial = i2c(port=1, address=0x3C)
device = sh1106(serial, width=128, height=64)

oled_lock = threading.Lock()
oled_stop_event = threading.Event()
oled_state = {
    "val_l": 0,
    "val_c": 0,
    "val_r": 0,
    "status_text": "KHOI DONG...",
    "speed_l": 0.0,
    "speed_r": 0.0,
}


def read_line():
    """
    Đọc 3 mắt cảm biến bằng kỹ thuật lấy mẫu đa số (Majority Vote)
    để loại bỏ nhiễu động cơ & nhấp nháy ở mép băng dính đen.
    Chuẩn hóa về:
      1 = Gặp VẠCH ĐEN (Line)
      0 = Nền trắng
    Trả về ((l, c, r), (raw_l, raw_c, raw_r)).
    """
    sum_l = 0
    sum_c = 0
    sum_r = 0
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


def clamp(val, low, high):
    return max(low, min(high, val))


def drive_motor(in1, in2, pwm, speed, brake=False):
    """
    Điều khiển 1 cụm động cơ TB6612:
      - speed > 0: tiến
      - speed < 0: lùi
      - speed == 0 & brake=False: thả trôi (coast) giúp cua 4WD mượt không bị khựng
      - speed == 0 & brake=True : phanh ngắn mạch (short brake) để dừng hẳn
    """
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


def draw_oled(val_l, val_c, val_r, status_text, speed_l, speed_r):
    with canvas(device) as draw:
        draw.rectangle(device.bounding_box, outline="white", fill="black")
        draw.text((8, 3), "DO LINE 3CH + 4WD", fill="white")
        draw.line((0, 14, 128, 14), fill="white")

        # 3 ô vuông mô phỏng mắt cảm biến (Tô trắng đặc khi gặp VẠCH ĐEN = 1)
        draw.rectangle((14, 19, 42, 36), outline="white", fill="white" if val_l else "black")
        draw.text((25, 22), "L", fill="black" if val_l else "white")

        draw.rectangle((50, 19, 78, 36), outline="white", fill="white" if val_c else "black")
        draw.text((61, 22), "C", fill="black" if val_c else "white")

        draw.rectangle((86, 19, 114, 36), outline="white", fill="white" if val_r else "black")
        draw.text((97, 22), "R", fill="black" if val_r else "white")

        draw.text((6, 40), status_text[:20], fill="white")
        draw.text((6, 52), f"L:{speed_l:+.2f}  R:{speed_r:+.2f}", fill="white")


def oled_worker():
    """Luồng nền vẽ OLED để I2C không làm đứng vòng dò line."""
    while not oled_stop_event.is_set():
        with oled_lock:
            snap = dict(oled_state)
        try:
            draw_oled(
                snap["val_l"],
                snap["val_c"],
                snap["val_r"],
                snap["status_text"],
                snap["speed_l"],
                snap["speed_r"],
            )
        except Exception:
            pass
        oled_stop_event.wait(OLED_INTERVAL)


oled_thread = threading.Thread(target=oled_worker, daemon=True)
oled_thread.start()

print("Đang chạy Dò Line 3 mắt (Tịnh tiến lệch trái/phải mượt + Mất line tự dừng không xoay)... Nhấn Ctrl+C để dừng.")
print(f"Cấu hình: BLACK_IS_LOW={BLACK_IS_LOW} | SWAP_LR={SWAP_LR} (1=Vạch đen, 0=Nền trắng)\n")

last_dir = 0                # Hướng lệch gần nhất (-1: trái, +1: phải, 0: thẳng)
lost_since = None
all_black_since = None
last_print_time = 0.0

try:
    while True:
        now = time.monotonic()
        (val_l, val_c, val_r), (raw_l, raw_c, raw_r) = read_line()
        state = (val_l, val_c, val_r)
        use_brake = False

        if state == (0, 1, 0):
            # Mắt giữa bắt đúng tâm line -> đi thẳng đều
            lost_since = None
            all_black_since = None
            last_dir = 0
            speed_l, speed_r = BASE_SPEED, BASE_SPEED
            status_text = "DI THANG"

        elif state == (1, 1, 0):
            # Line lệch nhẹ sang trái -> xe tịnh tiến lệch trái êm cho đến khi vào tâm
            lost_since = None
            all_black_since = None
            last_dir = -1
            speed_l, speed_r = DRIFT_SOFT_INNER, DRIFT_SOFT_OUTER
            status_text = "LECH TRAI NHE"

        elif state == (1, 0, 0):
            # Mắt giữa không thấy line, mắt TRÁI xác định được -> kéo xe sang trái về lại đường chính
            lost_since = None
            all_black_since = None
            last_dir = -1
            speed_l, speed_r = DRIFT_HARD_INNER, DRIFT_HARD_OUTER
            status_text = "VE LINE <- TRAI"

        elif state == (0, 1, 1):
            # Line lệch nhẹ sang phải -> xe tịnh tiến lệch phải êm cho đến khi vào tâm
            lost_since = None
            all_black_since = None
            last_dir = 1
            speed_l, speed_r = DRIFT_SOFT_OUTER, DRIFT_SOFT_INNER
            status_text = "LECH PHAI NHE"

        elif state == (0, 0, 1):
            # Mắt giữa không thấy line, mắt PHẢI xác định được -> kéo xe sang phải về lại đường chính
            lost_since = None
            all_black_since = None
            last_dir = 1
            speed_l, speed_r = DRIFT_HARD_OUTER, DRIFT_HARD_INNER
            status_text = "VE LINE -> PHAI"

        elif state == (1, 1, 1):
            # Cả 3 mắt thấy đen: chờ xác nhận liên tục 0.30s rồi dừng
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

        elif state == (1, 0, 1):
            # Gặp nhánh chữ Y hoặc nhiễu -> đi thẳng chậm
            lost_since = None
            all_black_since = None
            speed_l, speed_r = BASE_SPEED * 0.85, BASE_SPEED * 0.85
            status_text = "NHANH Y -> THANG"

        else:
            # (0, 0, 0) - Không thấy line: KHÔNG XOAY 360° -> giữ nhẹ 0.15s chống lọt khe rồi DỪNG HẲN
            all_black_since = None
            if lost_since is None:
                lost_since = now

            if (now - lost_since) <= LOST_GRACE_TIME and last_dir != 0:
                # Giữ tịnh tiến lệch nhẹ trong 0.15s phòng vạch đen vừa đi qua khe giữa 2 mắt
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

        set_motors(speed_l, speed_r, brake=use_brake)

        with oled_lock:
            oled_state["val_l"] = val_l
            oled_state["val_c"] = val_c
            oled_state["val_r"] = val_r
            oled_state["status_text"] = status_text
            oled_state["speed_l"] = speed_l
            oled_state["speed_r"] = speed_r

        if (now - last_print_time) >= PRINT_INTERVAL:
            print(
                f"RAW:{raw_l}{raw_c}{raw_r} | DEN:{val_l}{val_c}{val_r} | "
                f"DIR:{last_dir:+d} | {status_text:16s} | L:{speed_l:+.2f} R:{speed_r:+.2f}   ",
                end="\r",
            )
            last_print_time = now

        time.sleep(LOOP_DELAY)

except KeyboardInterrupt:
    print("\nĐã dừng chương trình dò line.")

finally:
    oled_stop_event.set()
    oled_thread.join(timeout=0.5)
    stop_all()
    time.sleep(0.05)
    release_motors()
    device.clear()
    print("Đã dừng 4 động cơ, tắt màn hình OLED và giải phóng GPIO an toàn.")
