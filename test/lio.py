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
BASE_SPEED = 0.16           # Tốc độ đi thẳng chậm, dễ bám line
SETTLE_SPEED = 0.14         # Tốc độ chậm ổn định sau khi thoát cua
SETTLE_TIME = 0.20          # Thời gian ổn định hướng sau cua (giây)

# Lắc trái/phải cực chậm bằng cơ chế nhích từng nhịp siêu ngắn (không giật, không quay vù)
TURN_SOFT_OUTER = 0.16      # Bánh ngoài khi lệch nhẹ (1,1,0) hoặc (0,1,1)
TURN_SOFT_INNER = 0.11      # Bánh trong tiến chậm -> chỉnh lái siêu nhẹ
TURN_SOFT_ON = 0.025        # Chạy 25ms / hãm 35ms khi lệch nhẹ
TURN_SOFT_OFF = 0.035

TURN_HARD_FWD = 0.16        # Bánh ngoài khi lệch nhiều (1,0,0) hoặc (0,0,1)
TURN_HARD_REV = 0.0         # KHÔNG đảo chiều bánh trong để tránh quay gắt
TURN_HARD_ON = 0.018        # Nhích cực ngắn 18ms / phanh hãm 55ms -> cua rất chậm
TURN_HARD_OFF = 0.055

# Quét tìm line góc hẹp Trái <-> Phải khi mất line (TUYỆT ĐỐI KHÔNG XOAY 360 ĐỘ)
SEARCH_SPEED = 0.16         # Tốc độ quét thấp
SEARCH_PULSE_ON = 0.018     # Nhích 18ms / nghỉ phanh 65ms (quay rất chậm từng chút một)
SEARCH_PULSE_OFF = 0.065
SEARCH_SWEEP_HALF = 0.65    # Quét ~45° sang hướng lệch cuối rồi dừng quay tiếp
SEARCH_SWEEP_BACK = 1.30    # Quét ngược lại qua tâm sang bên kia (~45° mỗi bên)
SEARCH_SWEEP_CENTER = 0.60  # Trả đầu xe về gần giữa rồi dừng nếu vẫn không thấy line
LOST_TIMEOUT = SEARCH_SWEEP_HALF + SEARCH_SWEEP_BACK + SEARCH_SWEEP_CENTER

# Xử lý gặp cả 3 mắt đen (1, 1, 1)
STOP_ON_ALL_BLACK = True
ALL_BLACK_CONFIRM_TIME = 0.30  # Phải thấy (1,1,1) liên tục 0.30s mới dừng (tránh dừng nhầm ở cua)

LOOP_DELAY = 0.003          # Vòng lặp phản hồi nhanh (~250 Hz), không làm trễ khi vào cua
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
serial = i2c(port=3, address=0x3C)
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


def is_pulse_on(now, on_time, off_time):
    """Tạo nhịp xoay-phanh xen kẽ để xe xoay thật chậm mà không bị chết máy ở PWM thấp."""
    period = on_time + off_time
    if period <= 0 or off_time <= 0:
        return True
    return (now % period) < on_time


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

print("Đang chạy Dò Line 3 mắt (Lọc đa số + Khóa hướng cua + Tìm line 3GĐ)... Nhấn Ctrl+C để dừng.")
print(f"Cấu hình: BLACK_IS_LOW={BLACK_IS_LOW} | SWAP_LR={SWAP_LR} (1=Vạch đen, 0=Nền trắng)\n")

last_dir = -1               # Hướng lệch cuối (-1: trái, +1: phải) - KHÔNG reset về 0
sharp_turn_lock = 0         # Khóa hướng cua gắt (-1/0/+1) cho đến khi mắt giữa bắt lại line
settle_until = 0.0          # Mốc thời gian chạy chậm ổn định hướng sau khi thoát cua gắt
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
            # Mắt giữa bắt đúng tâm line
            lost_since = None
            all_black_since = None
            if sharp_turn_lock != 0:
                # Vừa thoát cua gắt -> giảm tốc ngắn để ổn định thân xe, chống lắc sang bên kia
                sharp_turn_lock = 0
                settle_until = now + SETTLE_TIME

            if now < settle_until:
                speed_l, speed_r = SETTLE_SPEED, SETTLE_SPEED
                status_text = "ON DINH TAM"
            else:
                speed_l, speed_r = BASE_SPEED, BASE_SPEED
                status_text = "DI THANG"

        elif state == (1, 1, 0):
            # Line lệch nhẹ sang trái -> nhích chỉnh lái cực êm
            lost_since = None
            all_black_since = None
            last_dir = -1
            if sharp_turn_lock == 1:
                sharp_turn_lock = 0
            if is_pulse_on(now, TURN_SOFT_ON, TURN_SOFT_OFF):
                speed_l, speed_r = TURN_SOFT_INNER, TURN_SOFT_OUTER
            else:
                speed_l, speed_r = 0.0, 0.0
                use_brake = True
            status_text = "CUA TRAI NHE"

        elif state == (1, 0, 0):
            # Line lệch mạnh sang trái -> nhích xoay trái siêu chậm từng nhịp ngắn
            lost_since = None
            all_black_since = None
            last_dir = -1
            sharp_turn_lock = -1
            if is_pulse_on(now, TURN_HARD_ON, TURN_HARD_OFF):
                speed_l, speed_r = -TURN_HARD_REV, TURN_HARD_FWD
            else:
                speed_l, speed_r = 0.0, 0.0
                use_brake = True
            status_text = "CUA TRAI CHAM"

        elif state == (0, 1, 1):
            # Line lệch nhẹ sang phải -> nhích chỉnh lái cực êm
            lost_since = None
            all_black_since = None
            last_dir = 1
            if sharp_turn_lock == -1:
                sharp_turn_lock = 0
            if is_pulse_on(now, TURN_SOFT_ON, TURN_SOFT_OFF):
                speed_l, speed_r = TURN_SOFT_OUTER, TURN_SOFT_INNER
            else:
                speed_l, speed_r = 0.0, 0.0
                use_brake = True
            status_text = "CUA PHAI NHE"

        elif state == (0, 0, 1):
            # Line lệch mạnh sang phải -> nhích xoay phải siêu chậm từng nhịp ngắn
            lost_since = None
            all_black_since = None
            last_dir = 1
            sharp_turn_lock = 1
            if is_pulse_on(now, TURN_HARD_ON, TURN_HARD_OFF):
                speed_l, speed_r = TURN_HARD_FWD, -TURN_HARD_REV
            else:
                speed_l, speed_r = 0.0, 0.0
                use_brake = True
            status_text = "CUA PHAI CHAM"

        elif state == (1, 1, 1):
            # Cả 3 mắt thấy đen: chờ xác nhận liên tục 0.30s để tránh dừng nhầm ở cua gắt
            lost_since = None
            if all_black_since is None:
                all_black_since = now

            if STOP_ON_ALL_BLACK and (now - all_black_since) >= ALL_BLACK_CONFIRM_TIME:
                speed_l, speed_r = 0.0, 0.0
                use_brake = True
                status_text = "DUNG (3 MAT DEN)"
            else:
                # Tiếp tục đi chậm theo hướng đang cua (nếu đang khóa cua) hoặc tiến chậm
                if sharp_turn_lock < 0:
                    speed_l, speed_r = -TURN_HARD_REV * 0.7, TURN_HARD_FWD * 0.8
                elif sharp_turn_lock > 0:
                    speed_l, speed_r = TURN_HARD_FWD * 0.8, -TURN_HARD_REV * 0.7
                else:
                    speed_l, speed_r = SETTLE_SPEED, SETTLE_SPEED
                status_text = "3 MAT DEN..."

        elif state == (1, 0, 1):
            # Gặp nhánh chữ Y hoặc nhiễu -> bám nhẹ theo hướng gần nhất để không đâm vào khoảng trắng
            lost_since = None
            all_black_since = None
            if last_dir < 0:
                speed_l, speed_r = 0.10, 0.15
                status_text = "NHANH Y <- TRAI"
            else:
                speed_l, speed_r = 0.15, 0.10
                status_text = "NHANH Y -> PHAI"

        else:
            # (0, 0, 0) - Mất line: chỉ quét góc hẹp Trái <-> Phải (KHÔNG xoay 360° tránh đi ngược)
            all_black_since = None
            if lost_since is None:
                lost_since = now

            lost_elapsed = now - lost_since
            search_dir = sharp_turn_lock if sharp_turn_lock != 0 else last_dir

            if lost_elapsed > LOST_TIMEOUT:
                speed_l, speed_r = 0.0, 0.0
                use_brake = True
                status_text = "MAT LINE -> DUNG"
            elif lost_elapsed <= SEARCH_SWEEP_HALF:
                # GĐ1: Quét góc hẹp (~45°) sang hướng lệch cuối
                if is_pulse_on(now, SEARCH_PULSE_ON, SEARCH_PULSE_OFF):
                    if search_dir < 0:
                        speed_l, speed_r = -SEARCH_SPEED, SEARCH_SPEED
                    else:
                        speed_l, speed_r = SEARCH_SPEED, -SEARCH_SPEED
                else:
                    speed_l, speed_r = 0.0, 0.0
                    use_brake = True
                status_text = "QUET <- TRAI" if search_dir < 0 else "QUET -> PHAI"
            elif lost_elapsed <= (SEARCH_SWEEP_HALF + SEARCH_SWEEP_BACK):
                # GĐ2: Quét ngược lại qua tâm sang ~45° bên kia (không quay vòng tròn)
                if is_pulse_on(now, SEARCH_PULSE_ON, SEARCH_PULSE_OFF):
                    if search_dir < 0:
                        speed_l, speed_r = SEARCH_SPEED, -SEARCH_SPEED
                    else:
                        speed_l, speed_r = -SEARCH_SPEED, SEARCH_SPEED
                else:
                    speed_l, speed_r = 0.0, 0.0
                    use_brake = True
                status_text = "QUET -> PHAI" if search_dir < 0 else "QUET <- TRAI"
            else:
                # GĐ3: Trả đầu xe về gần hướng tiến rồi dừng an toàn
                if is_pulse_on(now, SEARCH_PULSE_ON, SEARCH_PULSE_OFF):
                    if search_dir < 0:
                        speed_l, speed_r = -SEARCH_SPEED, SEARCH_SPEED
                    else:
                        speed_l, speed_r = SEARCH_SPEED, -SEARCH_SPEED
                else:
                    speed_l, speed_r = 0.0, 0.0
                    use_brake = True
                status_text = "TRA TAM -> DUNG"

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
