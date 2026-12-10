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
BASE_SPEED = 0.32        # Tốc độ đi thẳng đúng tâm line
TURN_SOFT_OUTER = 0.34   # Bánh ngoài khi rẽ nhẹ (lệch nhẹ 2 mắt)
TURN_SOFT_INNER = 0.12   # Bánh trong khi rẽ nhẹ
TURN_HARD_FWD = 0.36     # Bánh tiến khi rẽ gắt (chỉ còn 1 mắt ngoài)
TURN_HARD_REV = 0.22     # Bánh lùi nhẹ để xoay chỉnh tâm nhanh
SEARCH_SPEED = 0.28      # Tốc độ xoay tại chỗ tìm lại line khi mất line
LOST_TIMEOUT = 2.0       # Giây: mất line quá thời gian này sẽ tự dừng an toàn
STOP_ON_ALL_BLACK = True # True: dừng khi cả 3 mắt đều đen (vạch đích / nhấc xe lên)

LOOP_DELAY = 0.02        # 50 Hz vòng điều khiển động cơ
OLED_INTERVAL = 0.12     # Cập nhật OLED mỗi 120ms để không làm trễ vòng dò line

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


def draw_oled(val_l, val_c, val_r, status_text, speed_l, speed_r):
    with canvas(device) as draw:
        draw.rectangle(device.bounding_box, outline="white", fill="black")
        draw.text((10, 3), "DO LINE DEN + 4WD", fill="white")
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


print("Đang chạy Dò Line ĐEN + Tự chỉnh hướng 4 bánh + OLED 1.3\"... Nhấn Ctrl+C để dừng.")
print(f"Chế độ cảm biến: BLACK_IS_LOW = {BLACK_IS_LOW} (1 = Vạch đen, 0 = Nền trắng)\n")

last_dir = 0            # -1: lệch trái gần nhất, +1: lệch phải gần nhất, 0: giữa
lost_since = None
last_oled_time = 0.0

try:
    while True:
        (val_l, val_c, val_r), (raw_l, raw_c, raw_r) = read_line()
        state = (val_l, val_c, val_r)
        now = time.monotonic()

        if state == (0, 1, 0):
            # Đúng tâm line -> Đi thẳng
            speed_l, speed_r = BASE_SPEED, BASE_SPEED
            status_text = "DI THANG"
            last_dir = 0
            lost_since = None

        elif state == (1, 1, 0):
            # Line lệch nhẹ sang trái -> Rẽ trái nhẹ để ôm lại tâm
            speed_l, speed_r = TURN_SOFT_INNER, TURN_SOFT_OUTER
            status_text = "RE TRAI NHE"
            last_dir = -1
            lost_since = None

        elif state == (1, 0, 0):
            # Line lệch nhiều sang trái -> Xoay rẽ trái gắt
            speed_l, speed_r = -TURN_HARD_REV, TURN_HARD_FWD
            status_text = "RE TRAI GAT"
            last_dir = -1
            lost_since = None

        elif state == (0, 1, 1):
            # Line lệch nhẹ sang phải -> Rẽ phải nhẹ để ôm lại tâm
            speed_l, speed_r = TURN_SOFT_OUTER, TURN_SOFT_INNER
            status_text = "RE PHAI NHE"
            last_dir = 1
            lost_since = None

        elif state == (0, 0, 1):
            # Line lệch nhiều sang phải -> Xoay rẽ phải gắt
            speed_l, speed_r = TURN_HARD_FWD, -TURN_HARD_REV
            status_text = "RE PHAI GAT"
            last_dir = 1
            lost_since = None

        elif state == (1, 1, 1):
            # Cả 3 mắt đều gặp đen (vạch ngang dừng / ngã tư / nhấc xe lên)
            lost_since = None
            if STOP_ON_ALL_BLACK:
                speed_l, speed_r = 0.0, 0.0
                status_text = "DUNG (3 MAT DEN)"
            else:
                speed_l, speed_r = BASE_SPEED * 0.75, BASE_SPEED * 0.75
                status_text = "NGA TU -> THANG"

        elif state == (1, 0, 1):
            # Gặp nhánh chữ Y hoặc nhiễu -> đi thẳng chậm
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

        # Xuất lệnh điều khiển động cơ
        set_motors(speed_l, speed_r)

        # In trạng thái ra Terminal (kèm raw GPIO để dễ kiểm tra chiều logic cảm biến)
        print(
            f"RAW:{raw_l}{raw_c}{raw_r} | DEN:{val_l}{val_c}{val_r} | "
            f"{status_text:16s} | L:{speed_l:+.2f} R:{speed_r:+.2f}   ",
            end="\r",
        )

        # Cập nhật OLED theo chu kỳ để giữ phản hồi động cơ mượt
        if (now - last_oled_time) >= OLED_INTERVAL:
            draw_oled(val_l, val_c, val_r, status_text, speed_l, speed_r)
            last_oled_time = now

        time.sleep(LOOP_DELAY)

except KeyboardInterrupt:
    print("\nĐã dừng chương trình dò line.")

finally:
    stop_all()
    time.sleep(0.05)
    release_motors()
    device.clear()
    print("Đã dừng 4 động cơ, tắt màn hình OLED và giải phóng GPIO an toàn.")
