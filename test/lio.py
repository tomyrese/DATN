import time
import RPi.GPIO as GPIO
from luma.core.interface.serial import i2c
from luma.core.render import canvas
from luma.oled.device import sh1106, ssd1306

# ==================== 1. CẤU HÌNH DÒ LINE (BCM) ====================
LINE_L = 10  # Pin 19
LINE_C = 9   # Pin 21
LINE_R = 11  # Pin 23

GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)

for pin in [LINE_L, LINE_C, LINE_R]:
    GPIO.setup(pin, GPIO.IN)

# ==================== 2. CẤU HÌNH MÀN HÌNH OLED 1.3" ====================
# Pin 3 = GPIO 2 (SDA), Pin 5 = GPIO 3 (SCL) -> Bus I2C port=1, địa chỉ mặc định 0x3C
serial = i2c(port=3, address=0x3C)

# Màn 1.3 inch thường dùng chip SH1106. 
# Nếu màn hình không lên hoặc bị lệch khung, đổi 'sh1106' thành 'ssd1306'
device = sh1106(serial, width=128, height=64)

print("Đang chạy test Dò line + OLED 1.3\"... Nhấn Ctrl+C để dừng.")

try:
    while True:
        val_l = GPIO.input(LINE_L)
        val_c = GPIO.input(LINE_C)
        val_r = GPIO.input(LINE_R)

        # Xác định trạng thái hướng đi từ 3 mắt cảm biến (1 = Vạch đen)
        state = (val_l, val_c, val_r)
        if state == (0, 1, 0):
            status_text = "DI THANG"
        elif state in [(1, 0, 0), (1, 1, 0)]:
            status_text = "LECH PHAI -> RE TRAI"
        elif state in [(0, 0, 1), (0, 1, 1)]:
            status_text = "LECH TRAI -> RE PHAI"
        elif state == (1, 1, 1):
            status_text = "NGA TU / VACH DUNG"
        else:
            status_text = "MAT LINE (0,0,0)"

        # In ra Terminal
        print(f"L:{val_l}  C:{val_c}  R:{val_r}  |  {status_text}          ", end="\r")

        # Vẽ giao diện lên màn hình OLED 128x64
        with canvas(device) as draw:
            # Khung viền ngoài
            draw.rectangle(device.bounding_box, outline="white", fill="black")
            
            # Tiêu đề
            draw.text((12, 4), "TEST DO LINE 3-CH", fill="white")
            draw.line((0, 16, 128, 16), fill="white")

            # Vẽ 3 ô vuông mô phỏng 3 mắt cảm biến (Tô trắng đặc nếu gặp vạch đen = 1)
            # Ô Trái (L)
            draw.rectangle((14, 22, 42, 40), outline="white", fill="white" if val_l else "black")
            draw.text((25, 26), "L", fill="black" if val_l else "white")

            # Ô Giữa (C)
            draw.rectangle((50, 22, 78, 40), outline="white", fill="white" if val_c else "black")
            draw.text((61, 26), "C", fill="black" if val_c else "white")

            # Ô Phải (R)
            draw.rectangle((86, 22, 114, 40), outline="white", fill="white" if val_r else "black")
            draw.text((97, 26), "R", fill="black" if val_r else "white")

            # Dòng trạng thái phía dưới
            draw.text((8, 48), status_text, fill="white")

        time.sleep(0.08)

except KeyboardInterrupt:
    print("\nĐã dừng test.")

finally:
    device.clear()  # Xóa sạch màn hình OLED trước khi thoát
    GPIO.cleanup([LINE_L, LINE_C, LINE_R])
    print("Đã tắt màn hình OLED và giải phóng GPIO dò line.")
