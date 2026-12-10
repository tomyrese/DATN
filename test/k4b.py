import time
from gpiozero import DigitalInputDevice, DigitalOutputDevice, PWMOutputDevice
from luma.core.interface.serial import i2c
from luma.core.render import canvas
from luma.oled.device import sh1106

# ==================== 1. CẤU HÌNH LOGIC & THÔNG SỐ VẬN HÀNH ====================
# True  -> Cảm biến xuất 0 (LOW, đèn LED tắt) khi gặp VẠCH ĐEN, 1 (HIGH, đèn sáng) trên nền trắng
# False -> Cảm biến xuất 1 (HIGH) khi gặp VẠCH ĐEN, 0 (LOW) trên nền trắng
BLACK_IS_LOW = True

PWM_FREQ = 1000
BASE_SPEED = 0.32          # Tốc độ đi thẳng đúng tâm line
TURN_SOFT_OUTER = 0.34     # Bánh ngoài khi rẽ nhẹ (2 mắt cùng gặp đen)
TURN_SOFT_INNER = 0.12     # Bánh trong khi rẽ nhẹ
TURN_HARD_FWD = 0.36       # Bánh tiến khi rẽ gắt (chỉ còn 1 mắt ngoài)
TURN_HARD_REV = 0.22       # Bánh lùi nhẹ để xoay chỉnh tâm nhanh
SEARCH_SPEED = 0.28        # Tốc độ xoay tại chỗ tìm lại line khi mất line
LOST_TIMEOUT = 2.0         # Giây: mất line quá thời gian này sẽ tự dừng an toàn
STOP_ON_ALL_BLACK = True   # True: dừng khi cả 3 mắt đều đen (vạch đích / nhấc xe lên)

OBSTACLE_STOP_CM = 15.0    # Dừng khẩn cấp nếu vật cản <= 15 cm (đặt 0 để tắt dừng siêu âm)

LOOP_DELAY = 0.02          # 50 Hz vòng điều khiển dò line
US_INTERVAL = 0.06         # Luân phiên đo siêu âm Trái/Phải mỗi 60ms tránh nhiễu chéo & giữ lái mượt
OLED_INTERVAL = 0.12       # Cập nhật OLED mỗi 120ms

# ==================== 2. CẤU HÌNH CẢM BIẾN (BCM) ====================
# Dò line 3 mắt
LINE_L = DigitalInputDevice(10, pull_up=None, active_state=True)  # Pin 19
LINE_C = DigitalInputDevice(9, pull_up=None, active_state=True)   # Pin 21
LINE_R = DigitalInputDevice(11, pull_up=None, active_state=True)  # Pin 23

# Cảm biến siêu âm Trái (U_US1)
TRIG_L = DigitalOutputDevice(17, initial_value=False)             # Pin 11
ECHO_L = DigitalInputDevice(27, pull_up=None, active_state=True)  # Pin 13

# Cảm biến siêu âm Phải (U_US2)
TRIG_R = DigitalOutputDevice(23, initial_value=False)             # Pin 16
ECHO_R = DigitalInputDevice(24, pull_up=None, active_state=True)  # Pin 18

# ==================== 3. CẤU HÌNH 2 DRIVER TB6612 (ĐÃ ĐẢO CHIỀU BÁNH PHẢI) ====================
# TB6612 TRÁI (U_TB1)
PWMA_L = PWMOutputDevice(13, frequency=PWM_FREQ)  # Pin 33
AIN2_L = DigitalOutputDevice(19)                  # Pin 35
AIN1_L = DigitalOutputDevice(26)                  # Pin 37

# TB6612 PHẢI (U_TB2) - Đã đảo chân giống 4b.py & lio.py để tiến cùng chiều với 2 bánh trái
PWMA_R = PWMOutputDevice(12, frequency=PWM_FREQ)  # Pin 32
AIN2_R = DigitalOutputDevice(16)                  # Pin 36 (đảo từ Pin 38)
AIN1_R = DigitalOutputDevice(20)                  # Pin 38 (đảo từ Pin 36)

# ==================== 4. CẤU HÌNH MÀN HÌNH OLED 1.3" ====================
serial = i2c(port=3, address=0x3C)
device = sh1106(serial, width=128, height=64)

time.sleep(0.2)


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


def get_distance(trig_dev, echo_dev, timeout_s=0.018):
    """Đo khoảng cách (cm) cho 1 cảm biến HC-SR04, trả về None nếu quá hạn."""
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

    duration = pulse_end - pulse_start
    return round((duration * 34300.0) / 2.0, 1)


def drive_motor(in1, in2, pwm, speed):
    speed = max(-1.0, min(1.0, speed))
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


def draw_oled(val_l, val_c, val_r, status_text, dist_l, dist_r, has_obstacle):
    txt_us_l = f"{dist_l:4.1f}cm" if dist_l is not None else " ERR "
    txt_us_r = f"{dist_r:4.1f}cm" if dist_r is not None else " ERR "

    with canvas(device) as draw:
        # Khung viền ngoài
        draw.rectangle(device.bounding_box, outline="white", fill="black")

        # --- NỬA TRÊN: HIỂN THỊ DÒ LINE ---
        draw.text((4, 3), f"{status_text[:19]}", fill="white")

        # 3 ô vuông mô phỏng mắt đọc L - C - R (Tô trắng đặc nếu gặp VẠCH ĐEN = 1)
        draw.rectangle((6, 16, 38, 31), outline="white", fill="white" if val_l else "black")
        draw.text((19, 19), "L", fill="black" if val_l else "white")

        draw.rectangle((48, 16, 80, 31), outline="white", fill="white" if val_c else "black")
        draw.text((61, 19), "C", fill="black" if val_c else "white")

        draw.rectangle((90, 16, 122, 31), outline="white", fill="white" if val_r else "black")
        draw.text((103, 19), "R", fill="black" if val_r else "white")

        # Đường kẻ ngang chia đôi màn hình
        draw.line((0, 35, 128, 35), fill="white")

        # --- NỬA DƯỚI: HIỂN THỊ KHOẢNG CÁCH 2 CẢM BIẾN ---
        draw.text((6, 39), f"KC Trai: {txt_us_l}", fill="white")
        draw.text((6, 51), f"KC Phai: {txt_us_r}", fill="white")

        # Cảnh báo chấm tròn đặc góc phải nếu có vật cản <= OBSTACLE_STOP_CM
        if has_obstacle:
            draw.ellipse((110, 42, 122, 54), outline="white", fill="white")


print("Đang chạy gộp: Dò Line ĐEN + 4WD + 2x HC-SR04 + OLED 1.3\"... (Nhấn Ctrl+C để dừng)")
print(f"BLACK_IS_LOW = {BLACK_IS_LOW} | Dừng vật cản <= {OBSTACLE_STOP_CM} cm\n")

last_dir = 0            # -1: lệch trái gần nhất, +1: lệch phải gần nhất, 0: giữa
lost_since = None
dist_l = None
dist_r = None
read_left_next = True
last_us_time = 0.0
last_oled_time = 0.0

try:
    while True:
        now = time.monotonic()

        # 1. Đọc 3 mắt dò line (chuẩn hóa 1 = VẠCH ĐEN, 0 = NỀN TRẮNG)
        (val_l, val_c, val_r), (raw_l, raw_c, raw_r) = read_line()
        state = (val_l, val_c, val_r)

        # 2. Luân phiên đọc 2 cảm biến HC-SR04 (tránh nhiễu chéo & không làm chậm vòng dò line)
        if (now - last_us_time) >= US_INTERVAL:
            if read_left_next:
                dist_l = get_distance(TRIG_L, ECHO_L)
            else:
                dist_r = get_distance(TRIG_R, ECHO_R)
            read_left_next = not read_left_next
            last_us_time = now

        has_obstacle = (
            OBSTACLE_STOP_CM > 0
            and (
                (dist_l is not None and dist_l <= OBSTACLE_STOP_CM)
                or (dist_r is not None and dist_r <= OBSTACLE_STOP_CM)
            )
        )

        # 3. Tính toán tốc độ 4 bánh (ưu tiên dừng an toàn nếu có vật cản)
        if has_obstacle:
            speed_l, speed_r = 0.0, 0.0
            status_text = "VAT CAN -> DUNG"
            lost_since = None

        elif state == (0, 1, 0):
            # Mắt giữa đen -> Đi thẳng
            speed_l, speed_r = BASE_SPEED, BASE_SPEED
            status_text = "DI THANG"
            last_dir = 0
            lost_since = None

        elif state == (1, 1, 0):
            # Trái + Giữa đen -> Rẽ trái nhẹ
            speed_l, speed_r = TURN_SOFT_INNER, TURN_SOFT_OUTER
            status_text = "RE TRAI NHE"
            last_dir = -1
            lost_since = None

        elif state == (1, 0, 0):
            # Chỉ Trái đen -> Rẽ trái gắt
            speed_l, speed_r = -TURN_HARD_REV, TURN_HARD_FWD
            status_text = "RE TRAI GAT"
            last_dir = -1
            lost_since = None

        elif state == (0, 1, 1):
            # Giữa + Phải đen -> Rẽ phải nhẹ
            speed_l, speed_r = TURN_SOFT_OUTER, TURN_SOFT_INNER
            status_text = "RE PHAI NHE"
            last_dir = 1
            lost_since = None

        elif state == (0, 0, 1):
            # Chỉ Phải đen -> Rẽ phải gắt
            speed_l, speed_r = TURN_HARD_FWD, -TURN_HARD_REV
            status_text = "RE PHAI GAT"
            last_dir = 1
            lost_since = None

        elif state == (1, 1, 1):
            # Cả 3 mắt đen (vạch ngang dừng / ngã tư / nhấc xe lên)
            lost_since = None
            if STOP_ON_ALL_BLACK:
                speed_l, speed_r = 0.0, 0.0
                status_text = "DUNG (3 MAT DEN)"
            else:
                speed_l, speed_r = BASE_SPEED * 0.75, BASE_SPEED * 0.75
                status_text = "NGA TU -> THANG"

        elif state == (1, 0, 1):
            # Nhánh chữ Y / nhiễu -> đi thẳng chậm
            speed_l, speed_r = BASE_SPEED * 0.7, BASE_SPEED * 0.7
            status_text = "NHANH Y -> THANG"
            lost_since = None

        else:
            # (0, 0, 0) - Mất line: tự xoay theo hướng lệch cuối để tìm lại line
            if lost_since is None:
                lost_since = now

            if (now - lost_since) > LOST_TIMEOUT or last_dir == 0:
                speed_l, speed_r = 0.0, 0.0
                status_text = "MAT LINE -> DUNG"
            elif last_dir < 0:
                speed_l, speed_r = -SEARCH_SPEED, SEARCH_SPEED
                status_text = "TIM LINE <- TRAI"
            else:
                speed_l, speed_r = SEARCH_SPEED, -SEARCH_SPEED
                status_text = "TIM LINE -> PHAI"

        # 4. Xuất lệnh điều khiển động cơ
        set_motors(speed_l, speed_r)

        # In ra Terminal kiểm tra
        txt_us_l = f"{dist_l:4.1f}cm" if dist_l is not None else " ERR "
        txt_us_r = f"{dist_r:4.1f}cm" if dist_r is not None else " ERR "
        print(
            f"RAW:{raw_l}{raw_c}{raw_r} DEN:{val_l}{val_c}{val_r} | {status_text:16s} | "
            f"L:{speed_l:+.2f} R:{speed_r:+.2f} | US_L:{txt_us_l} US_R:{txt_us_r}   ",
            end="\r",
        )

        # 5. Cập nhật hiển thị lên OLED 128x64 theo chu kỳ
        if (now - last_oled_time) >= OLED_INTERVAL:
            draw_oled(val_l, val_c, val_r, status_text, dist_l, dist_r, has_obstacle)
            last_oled_time = now

        time.sleep(LOOP_DELAY)

except KeyboardInterrupt:
    print("\nNgười dùng dừng chương trình.")

finally:
    stop_all()
    time.sleep(0.05)
    release_motors()
    device.clear()
    print("Đã dừng 4 động cơ, tắt màn hình OLED và giải phóng GPIO an toàn.")
