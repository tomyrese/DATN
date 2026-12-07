import time
import RPi.GPIO as GPIO
from luma.core.interface.serial import i2c
from luma.core.render import canvas
from luma.oled.device import sh1106

# ==================== 1. CẤU HÌNH CHÂN (BCM) ====================
# Dò line 3 mắt
LINE_L = 10  # Pin 19
LINE_C = 9   # Pin 21
LINE_R = 11  # Pin 23

# Cảm biến siêu âm Trái (U_US1)
TRIG_L = 17  # Pin 11
ECHO_L = 27  # Pin 13

# Cảm biến siêu âm Phải (U_US2)
TRIG_R = 23  # Pin 16
ECHO_R = 24  # Pin 18

GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)

for pin in [LINE_L, LINE_C, LINE_R, ECHO_L, ECHO_R]:
    GPIO.setup(pin, GPIO.IN)

for pin in [TRIG_L, TRIG_R]:
    GPIO.setup(pin, GPIO.OUT)
    GPIO.output(pin, False)

# ==================== 2. CẤU HÌNH MÀN HÌNH OLED 1.3" ====================
serial = i2c(port=3, address=0x3C)
device = sh1106(serial, width=128, height=64)

time.sleep(0.2)


def get_distance(trig_pin, echo_pin):
    """Đo khoảng cách (cm) cho 1 cảm biến HC-SR04, trả về None nếu mất Echo"""
    GPIO.output(trig_pin, True)
    time.sleep(0.00001)
    GPIO.output(trig_pin, False)

    pulse_start = time.time()
    pulse_end = time.time()
    timeout = pulse_start + 0.025  # Giới hạn ~4.2m tránh treo vòng lặp

    while GPIO.input(echo_pin) == 0:
        pulse_start = time.time()
        if pulse_start > timeout:
            return None

    while GPIO.input(echo_pin) == 1:
        pulse_end = time.time()
        if pulse_end > timeout:
            return None

    duration = pulse_end - pulse_start
    return round((duration * 34300) / 2, 1)


print("Đang chạy test gộp: Dò line + 2x HC-SR04 + OLED 1.3\"... (Nhấn Ctrl+C để dừng)")

try:
    while True:
        # 1. Đọc 3 mắt dò line
        val_l = GPIO.input(LINE_L)
        val_c = GPIO.input(LINE_C)
        val_r = GPIO.input(LINE_R)

        state = (val_l, val_c, val_r)
        if state == (0, 1, 0):
            line_text = "DI THANG"
        elif state in [(1, 0, 0), (1, 1, 0)]:
            line_text = "RE TRAI"
        elif state in [(0, 0, 1), (0, 1, 1)]:
            line_text = "RE PHAI"
        elif state == (1, 1, 1):
            line_text = "NGA TU"
        else:
            line_text = "MAT LINE"

        # 2. Đọc lần lượt 2 cảm biến HC-SR04 (nghỉ 25ms giữa 2 lần bắn tránh nhiễu chéo)
        dist_l = get_distance(TRIG_L, ECHO_L)
        time.sleep(0.025)
        dist_r = get_distance(TRIG_R, ECHO_R)

        txt_us_l = f"{dist_l:4.1f}cm" if dist_l is not None else " ERR "
        txt_us_r = f"{dist_r:4.1f}cm" if dist_r is not None else " ERR "

        # In ra Terminal kiểm tra
        print(f"Line:[{val_l}{val_c}{val_r}] {line_text:8s} | US_L:{txt_us_l} | US_R:{txt_us_r}   ", end="\r")

        # 3. Cập nhật hiển thị lên OLED 128x64
        with canvas(device) as draw:
            # Khung viền ngoài
            draw.rectangle(device.bounding_box, outline="white", fill="black")

            # --- NỬA TRÊN: HIỂN THỊ DÒ LINE ---
            draw.text((4, 3), f"LINE: {line_text}", fill="white")

            # 3 ô vuông mô phỏng mắt đọc L - C - R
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

            # Cảnh báo chấm tròn đặc góc phải nếu có vật cản <= 15cm
            if (dist_l is not None and dist_l <= 15.0) or (dist_r is not None and dist_r <= 15.0):
                draw.ellipse((110, 42, 122, 54), outline="white", fill="white")

        time.sleep(0.05)

except KeyboardInterrupt:
    print("\nNgười dùng dừng chương trình.")

finally:
    device.clear()
    GPIO.cleanup([LINE_L, LINE_C, LINE_R, TRIG_L, ECHO_L, TRIG_R, ECHO_R])
    print("Đã tắt màn hình OLED và giải phóng các chân cảm biến.")