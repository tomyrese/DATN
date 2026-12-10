import threading
import time
from gpiozero import DigitalInputDevice, DigitalOutputDevice, PWMOutputDevice
from luma.core.interface.serial import i2c
from luma.core.render import canvas
from luma.oled.device import sh1106

# ==================== 1. CẤU HÌNH LOGIC CẢM BIẾN & TỐC ĐỘ ====================
# True  -> Cảm biến xuất 0 (LOW) khi gặp VẠCH ĐEN, 1 (HIGH) trên nền trắng
# False -> Cảm biến xuất 1 (HIGH) khi gặp VẠCH ĐEN, 0 (LOW) trên nền trắng
BLACK_IS_LOW = True

PWM_FREQ = 1000
BASE_SPEED = 0.28           # Tốc độ đi thẳng đúng tâm line (giảm nhẹ để ôm cua chắc)
MAX_SPEED = 0.38            # Giới hạn tốc độ tối đa mỗi bên bánh
MAX_REV_SPEED = 0.22        # Giới hạn tốc độ lùi bánh trong khi xoay gắt
CURVE_SLOWDOWN = 0.08       # Tự giảm tốc độ tiến theo độ lệch |error| khi vào cua

# Tham số bộ điều khiển PD (giúp ôm cua mượt, chống lắc qua lại)
KP = 0.15                   # Độ nhạy đánh lái theo độ lệch
KD = 0.015                  # Độ hãm dao động khi xe xoay về tâm line
ERROR_FILTER_TAU = 0.035    # Hằng số lọc nhiễu cảm biến (giây)
MAX_SLEW_RATE = 6.0         # Giới hạn gia tốc đổi tốc độ bánh/giây (tránh giật trượt bánh)

# Tham số tìm lại line khi mất line (0, 0, 0)
SEARCH_SPEED = 0.26         # Tốc độ xoay tại chỗ tìm lại line
SEARCH_PRIMARY_TIME = 1.2   # Giây xoay theo hướng lệch cuối trước khi đảo chiều quét
LOST_TIMEOUT = 3.5          # Giây: mất line quá thời gian này mới dừng an toàn

# Xử lý gặp cả 3 mắt đen (1, 1, 1)
STOP_ON_ALL_BLACK = True
ALL_BLACK_CONFIRM_TIME = 0.25  # Phải thấy (1,1,1) liên tục 0.25s mới dừng (tránh dừng nhầm ở cua gắt)

LOOP_DELAY = 0.005          # ~200 Hz vòng điều khiển động cơ (phản hồi nhanh, không bỏ sót mắt)
PRINT_INTERVAL = 0.08       # In terminal mỗi 80ms
OLED_INTERVAL = 0.15        # Cập nhật OLED trên luồng riêng mỗi 150ms (không làm đứng vòng dò line)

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
serial = i2c(port=3, address=0x3C)
device = sh1106(serial, width=128, height=64)

# Bảng ánh xạ trạng thái 3 mắt cảm biến -> độ lệch vị trí line
# Âm = line ở bên trái (cần rẽ trái), Dương = line ở bên phải (cần rẽ phải)
ERROR_MAP = {
    (1, 0, 0): -2.0,
    (1, 1, 0): -1.0,
    (0, 1, 0): 0.0,
    (0, 1, 1): 1.0,
    (0, 0, 1): 2.0,
}

# Trạng thái chia sẻ cho luồng vẽ OLED không chặn vòng điều khiển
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
    Đọc 3 mắt cảm biến và chuẩn hóa về:
      1 = Gặp VẠCH ĐEN (Line)
      0 = Nền trắng
    Trả về ((l, c, r), (raw_l, raw_c, raw_r)).
    """
    raw_l = int(LINE_L.value)
    raw_c = int(LINE_C.value)
    raw_r = int(LINE_R.value)
    if BLACK_IS_LOW:
        return (1 - raw_l, 1 - raw_c, 1 - raw_r), (raw_l, raw_c, raw_r)
    return (raw_l, raw_c, raw_r), (raw_l, raw_c, raw_r)


def clamp(val, low, high):
    return max(low, min(high, val))


def slew_limit(current, target, max_delta):
    if target > current + max_delta:
        return current + max_delta
    if target < current - max_delta:
        return current - max_delta
    return target


def drive_motor(in1, in2, pwm, speed):
    speed = clamp(speed, -1.0, 1.0)
    if speed > 0:
        in1.on()
        in2.off()
        pwm.value = speed
    elif speed < 0:
        in1.off()
        in2.on()
        pwm.value = abs(speed)
    else:
        in1.on()
        in2.on()
        pwm.value = 1.0


def set_motors(left_speed, right_speed):
    drive_motor(AIN1_L, AIN2_L, PWMA_L, left_speed)
    drive_motor(AIN1_R, AIN2_R, PWMA_R, right_speed)


def stop_all():
    set_motors(0.0, 0.0)


def release_motors():
    AIN1_L.off(); AIN2_L.off(); PWMA_L.value = 0
    AIN1_R.off(); AIN2_R.off(); PWMA_R.value = 0


def draw_oled(val_l, val_c, val_r, status_text, speed_l, speed_r):
    with canvas(device) as draw:
        draw.rectangle(device.bounding_box, outline="white", fill="black")
        draw.text((10, 3), "DO LINE PD + 4WD", fill="white")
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
    """Luồng nền vẽ OLED để I2C không bao giờ làm khựng vòng điều khiển dò line."""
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

print("Đang chạy Dò Line ĐEN (PD mượt + Quét tìm line 2 chiều + OLED nền)... Nhấn Ctrl+C để dừng.")
print(f"Chế độ cảm biến: BLACK_IS_LOW = {BLACK_IS_LOW} (1 = Vạch đen, 0 = Nền trắng)\n")

last_dir = -1               # Luôn nhớ hướng lệch cuối (-1: trái, +1: phải), KHÔNG reset về 0
filtered_error = 0.0
prev_filtered_error = 0.0
cur_speed_l = 0.0
cur_speed_r = 0.0

lost_since = None
all_black_since = None
last_loop_time = time.monotonic()
last_print_time = 0.0

try:
    while True:
        now = time.monotonic()
        dt = max(0.001, min(0.1, now - last_loop_time))
        last_loop_time = now

        (val_l, val_c, val_r), (raw_l, raw_c, raw_r) = read_line()
        state = (val_l, val_c, val_r)
        immediate_stop = False

        if state in ERROR_MAP:
            error = ERROR_MAP[state]
            lost_since = None
            all_black_since = None

            # Chỉ cập nhật last_dir khi có lệch thực sự, giữ nguyên khi đi thẳng (0, 1, 0)
            if error < 0:
                last_dir = -1
            elif error > 0:
                last_dir = 1

            # Lọc mượt sai số + tính đạo hàm để giảm lắc khi vào/ra cua
            alpha = dt / (ERROR_FILTER_TAU + dt)
            filtered_error = alpha * error + (1.0 - alpha) * filtered_error
            d_error = clamp((filtered_error - prev_filtered_error) / dt, -12.0, 12.0)
            prev_filtered_error = filtered_error

            # Tự giảm tốc tiến khi độ lệch lớn để ôm cua gắt không bị văng khỏi line
            fwd = max(0.10, BASE_SPEED - CURVE_SLOWDOWN * abs(filtered_error))
            steer = KP * filtered_error + KD * d_error

            target_l = clamp(fwd + steer, -MAX_REV_SPEED, MAX_SPEED)
            target_r = clamp(fwd - steer, -MAX_REV_SPEED, MAX_SPEED)

            if state == (0, 1, 0):
                status_text = "DI THANG"
            elif state == (1, 1, 0):
                status_text = "OM CUA TRAI NHE"
            elif state == (1, 0, 0):
                status_text = "OM CUA TRAI GAT"
            elif state == (0, 1, 1):
                status_text = "OM CUA PHAI NHE"
            else:
                status_text = "OM CUA PHAI GAT"

        elif state == (1, 1, 1):
            # Cả 3 mắt cùng thấy đen: chờ xác nhận liên tục tránh dừng nhầm khi vào cua gắt
            lost_since = None
            if all_black_since is None:
                all_black_since = now

            if STOP_ON_ALL_BLACK and (now - all_black_since) >= ALL_BLACK_CONFIRM_TIME:
                target_l, target_r = 0.0, 0.0
                immediate_stop = True
                status_text = "DUNG (3 MAT DEN)"
            else:
                target_l = BASE_SPEED * 0.55
                target_r = BASE_SPEED * 0.55
                status_text = "3 MAT DEN..."

        elif state == (1, 0, 1):
            # Gặp nhánh chữ Y hoặc nhiễu -> giảm tốc đi thẳng nhẹ
            lost_since = None
            all_black_since = None
            target_l = BASE_SPEED * 0.65
            target_r = BASE_SPEED * 0.65
            status_text = "NHANH Y -> THANG"

        else:
            # (0, 0, 0) - Mất line: xoay theo hướng lệch cuối; nếu không thấy sẽ đảo chiều quét lại
            all_black_since = None
            if lost_since is None:
                lost_since = now

            lost_elapsed = now - lost_since
            # Giữ trạng thái bộ lọc theo hướng đang tìm để khi bắt lại line không bị giật đạo hàm
            prev_filtered_error = filtered_error

            if lost_elapsed > LOST_TIMEOUT:
                target_l, target_r = 0.0, 0.0
                immediate_stop = True
                status_text = "MAT LINE -> DUNG"
            else:
                # Giai đoạn 1: xoay theo last_dir; Giai đoạn 2: đảo chiều quét ngược lại nếu bị quá đà
                search_dir = last_dir if lost_elapsed <= SEARCH_PRIMARY_TIME else -last_dir
                if search_dir < 0:
                    target_l, target_r = -SEARCH_SPEED, SEARCH_SPEED
                    status_text = "TIM LINE <- TRAI"
                else:
                    target_l, target_r = SEARCH_SPEED, -SEARCH_SPEED
                    status_text = "TIM LINE -> PHAI"

        # Làm mượt tốc độ động cơ để 4 bánh không bị trượt/giật khi đổi hướng
        if immediate_stop:
            cur_speed_l, cur_speed_r = 0.0, 0.0
        else:
            max_delta = MAX_SLEW_RATE * dt
            cur_speed_l = slew_limit(cur_speed_l, target_l, max_delta)
            cur_speed_r = slew_limit(cur_speed_r, target_r, max_delta)

        set_motors(cur_speed_l, cur_speed_r)

        # Cập nhật dữ liệu cho luồng OLED
        with oled_lock:
            oled_state["val_l"] = val_l
            oled_state["val_c"] = val_c
            oled_state["val_r"] = val_r
            oled_state["status_text"] = status_text
            oled_state["speed_l"] = cur_speed_l
            oled_state["speed_r"] = cur_speed_r

        # In trạng thái ra Terminal theo chu kỳ
        if (now - last_print_time) >= PRINT_INTERVAL:
            print(
                f"RAW:{raw_l}{raw_c}{raw_r} | DEN:{val_l}{val_c}{val_r} | "
                f"{status_text:16s} | L:{cur_speed_l:+.2f} R:{cur_speed_r:+.2f}   ",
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
