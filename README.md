# ĐỒ ÁN TỐT NGHIỆP: ROBOT 4WD TỰ HÀNH SỬ DỤNG RASPBERRY PI 4 (PCB 2 LỚP)

Hệ thống thiết kế phần cứng điện tử (bo mạch Carrier PCB 2 lớp siêu nhỏ gọn) và phần mềm điều khiển, dẫn đường tự hành cho **Robot 4 bánh (4WD)** sử dụng **Raspberry Pi 4**, tích hợp mạch nguồn hạ áp **XL4015**, 2 mạch cầu H công suất **TB6612FNG**, 2 cảm biến siêu âm **HC-SR04**, cảm biến dò line 3 kênh **TCRT5000** và màn hình **OLED 1.3" I2C (SH1106 / SSD1306)**.

![PCB 3D Isometric](images/pcb_2layer_routed_3d_iso.png)

---

## 1. THÔNG SỐ KỸ THUẬT PHẦN CỨNG & PCB

| Tiêu chuẩn / Thông số | Giá trị thiết kế | Ghi chú kỹ thuật |
| :--- | :--- | :--- |
| **Kích thước bo mạch** | **78.5 mm × 50.5 mm** | Thu gọn 16.7% diện tích (3.964 mm²), có 4 lỗ bắt ốc M2.5 |
| **Số lớp mạch (Layers)** | **2 lớp (`F.Cu` & `B.Cu`)** | Đi dây tối ưu 2 mặt theo chuẩn IPC-2221, sẵn sàng xuất Gerber |
| **Kiến trúc Mass (GND)** | **Solid GND Plane (`B.Cu`) + Power Trunk 1.5 mm** | Phủ đồng GND toàn mặt dưới + cầu nối GND 1.1 mm (4 via cầu GND, tổng 19 via) |
| **Chuẩn chân linh kiện (THT)** | **Chuẩn hóa theo datasheet & KiCad** | Domino 5.08 mm: lỗ 1.3 / pad 2.3 mm; Header 2.54 mm: lỗ 1.0 / pad 1.6 mm; `D1`: lỗ 1.4 / pad 2.3 mm; `C1`: lỗ 0.9 / pad 1.7 mm; `C2–C5`: lỗ 0.8 / pad 1.5 mm |
| **Độ rộng đường mạch** | **0.60 mm – 1.80 mm (0 góc vuông 90°)** | Tín hiệu **0.60 mm**; `/+3V3` **0.75 mm**; động cơ **1.00 mm**; `/+5V` & `/VM` **1.40 mm**; `/BAT+` **1.80 mm** |
| **Khoảng hở cách điện (Clearance)** | **≥ 0.25 mm (12V–3.3V ≥ 0.65–3.0 mm)** | Tách vùng 12V sang cạnh phải, toàn bộ góc bo tù 135°, đạt chuẩn IPC-2221 / JLCPCB |
| **Bảo vệ & Lọc nhiễu** | **Diode `D1` (1N5408) + 4× tụ gốm 100 nF (`C2–C5`)** | Chống ngược cực pin (crowbar nổ cầu chì 7.5A) & lọc nhiễu cao tần từng khối nguồn |
| **Nguồn & Logic HC-SR04P** | **3.3V trực tiếp (`/+3V3_LOGIC`)** | Dùng bản HC-SR04P (3.3V–5V), Echo xuất trực tiếp 3.3V an toàn cho GPIO Pi 4 |
| **KiCad ERC / DRC** | **0 lỗi (Zero ERC & DRC Errors)** | Đã kiểm tra ERC & DRC đầy đủ trên KiCad 10.0 |

| Mặt trên (3D Top) | Mặt dưới (3D Bottom) |
| :---: | :---: |
| ![PCB 3D Top](images/pcb_2layer_routed_3d_top.png) | ![PCB 3D Bottom](images/pcb_2layer_routed_3d_bottom.png) |

---

## 2. BẢNG QUY HOẠCH CHÂN GPIO RASPBERRY PI 4 (HEADER 2×20)

Toàn bộ kết nối đã được đồng bộ 100% giữa sơ đồ nguyên lý (`robot_electronics.kicad_sch`), mạch in (`robot_electronics.kicad_pcb`), mã nguồn chính (`code/python/config.py`) và bộ script kiểm thử nhanh (`test/`).

### A. Khối Động cơ 4WD (2× Driver TB6612FNG)
> **Lưu ý:** Chân `STBY` và `VCC` logic của cả `U_TB1` và `U_TB2` được nối cứng vào đường nguồn `/+3V3_LOGIC` (Header Pin 1) trên PCB để luôn sẵn sàng hoạt động.

| Khối động cơ | Tín hiệu | Physical Pin | BCM GPIO | Chức năng |
| :--- | :--- | :---: | :---: | :--- |
| **Trái (`U_TB1`: `J_M1`, `J_M2`)** | `/PWMA_L` | Pin 33 | **GPIO 13** | Hardware PWM1 điều tốc 2 bánh trái |
| | `/AIN1_L` | Pin 37 | **GPIO 26** | Logic đảo chiều 1 |
| | `/AIN2_L` | Pin 35 | **GPIO 19** | Logic đảo chiều 2 |
| **Phải (`U_TB2`: `J_M3`, `J_M4`)** | `/PWMA_R` | Pin 32 | **GPIO 12** | Hardware PWM0 điều tốc 2 bánh phải |
| | `/AIN1_R` | Pin 36 | **GPIO 16** | Logic đảo chiều 1 |
| | `/AIN2_R` | Pin 38 | **GPIO 20** | Logic đảo chiều 2 |

### B. Khối Cảm biến & Hiển thị

| Thiết bị | Tín hiệu | Physical Pin | BCM GPIO | Chức năng / Điện áp |
| :--- | :--- | :---: | :---: | :--- |
| **Siêu âm Trái (`U_US1`)** | `/TRIG_L` | Pin 11 | **GPIO 17** | Xung kích Trig (3.3V) |
| | `/ECHO_L` | Pin 13 | **GPIO 27** | Phản hồi Echo trực tiếp 3.3V (VCC = `/+3V3_LOGIC`) |
| **Siêu âm Phải (`U_US2`)** | `/TRIG_R` | Pin 16 | **GPIO 23** | Xung kích Trig (3.3V) |
| | `/ECHO_R` | Pin 18 | **GPIO 24** | Phản hồi Echo trực tiếp 3.3V (VCC = `/+3V3_LOGIC`) |
| **Dò Line 3 Kênh (`U_LINE`)** | `/LINE_L` | Pin 19 | **GPIO 10** | Mắt dò line Trái (3.3V) |
| | `/LINE_C` | Pin 21 | **GPIO 9** | Mắt dò line Giữa (3.3V) |
| | `/LINE_R` | Pin 23 | **GPIO 11** | Mắt dò line Phải (3.3V) |
| **OLED 1.3" I2C (`J_OLED`)** | `/I2C_SDA` | Pin 3 | **GPIO 2** | Dữ liệu I2C SDA (địa chỉ `0x3C`) |
| | `/I2C_SCL` | Pin 5 | **GPIO 3** | Xung nhịp I2C SCL |

### C. Khối Nguồn & Mass
- **Pin 1 (`/+3V3_LOGIC`)**: Cấp nguồn 3.3V cho logic `U_TB1`, `U_TB2` (`VCC`/`STBY`), 2 cảm biến siêu âm `U_US1`, `U_US2`, cảm biến dò line `U_LINE` và `J_OLED`.
- **Pin 2, 4 (`/+5V_PWR`)**: Nguồn 5.1V từ mạch Buck **XL4015** cấp cho Raspberry Pi 4.
- **Pin 6, 39 (`GND`)**: Hệ thống Mass Star-Tree (tách nhánh công suất và tín hiệu).

---

## 3. CẤU TRÚC DỰ ÁN

```text
.
├── code/                                      # Mã nguồn phần mềm điều khiển chính
│   ├── python/                                # Thư viện & chương trình điều khiển Python
│   │   ├── config.py                          # Ánh xạ chân GPIO đồng bộ 100% với PCB 2 lớp
│   │   ├── motor_controller.py                # Driver điều khiển 4 bánh TB6612FNG (hỗ trợ Pi & giả lập)
│   │   ├── ultrasonic_sensor.py               # Module đọc 2 cảm biến siêu âm HC-SR04
│   │   ├── auto_drive.py                      # Thuật toán tự lái tránh vật cản
│   │   ├── autonomous_navigator.py            # Bộ dẫn đường tự hành tích hợp
│   │   ├── test_all_motors.py                 # Kiểm thử tổng hợp cả 4 bánh
│   │   ├── test_left_motors.py                # Kiểm thử 2 bánh trái
│   │   ├── test_right_motors.py               # Kiểm thử 2 bánh phải
│   │   ├── test_ultrasonic.py                 # Kiểm thử 2 cảm biến siêu âm
│   │   ├── diagnose_right_pins.py             # Công cụ chẩn đoán từng chân GPIO bánh phải
│   │   └── requirements.txt                   # Danh sách thư viện Python phụ thuộc
│   ├── website/                               # Web Dashboard điều khiển & giám sát qua WiFi
│   │   ├── index.html                         # Giao diện điều khiển trực tuyến
│   │   ├── style.css                          # Giao diện Dark Mode hiện đại
│   │   ├── app.js                             # Logic điều khiển phím nóng & gọi REST API
│   │   ├── server.py                          # HTTP & REST API Server
│   │   └── data/                              # Dữ liệu cấu hình AI, nhiệm vụ, phiên & nhật ký
│   └── README.md                              # Hướng dẫn chi tiết vận hành phần mềm
├── test/                                      # Bộ script kiểm thử nhanh phần cứng trên Raspberry Pi
│   ├── 4b.py                                  # Test nhanh 4 bánh (trái, phải, tiến cả 4 bánh) bằng gpiozero
│   ├── hc.py                                  # Test đọc khoảng cách 2 cảm biến siêu âm HC-SR04
│   ├── li.py                                  # Test đọc trạng thái 3 mắt cảm biến dò line TCRT5000
│   ├── lio.py                                 # Test gộp cảm biến dò line + hiển thị màn hình OLED 1.3"
│   └── k4b.py                                 # Test tổng hợp dò line + 2× HC-SR04 + hiển thị OLED 1.3"
├── gerbers/                                   # Bộ tệp Gerber & khoan lỗ (.drl) sẵn sàng đặt mạch
├── images/                                    # Ảnh render 3D bo mạch PCB 2 lớp (Top / Bottom / Iso)
├── extracted_imgs/                            # Ảnh render 2D & 3D trích xuất phục vụ báo cáo
├── libraries/                                 # Thư viện Symbol & Footprint KiCad tùy chỉnh
├── luudo/                                     # Lưu đồ thuật toán & sơ đồ khối (.drawio, .png)
├── scripts/                                   # Script tự động tạo, đi dây & render PCB 2 lớp
├── robot_electronics.kicad_pro                # Tệp dự án KiCad chính thức
├── robot_electronics.kicad_sch                # Sơ đồ nguyên lý (Schematic)
├── robot_electronics.kicad_pcb                # Thiết kế mạch in 2 lớp (PCB Layout)
├── Pi4_Robot_Carrier_BOM.csv                  # Bảng kê danh mục linh kiện (BOM)
├── PL2_Robot_TuHanh_Pi44.docx                 # Tài liệu báo cáo đồ án tốt nghiệp
└── KLTN_DeCuong_NguyenPhuQuy_LeMinhNgoc.pptx  # Slide thuyết trình đề cương khóa luận
```

---

## 4. HƯỚNG DẪN CHẠY PHẦN MỀM & KIỂM THỬ

### A. Cài đặt thư viện phụ thuộc
```bash
pip install -r code/python/requirements.txt
```
*(Nếu chạy các script hiển thị OLED trong `test/`, cài thêm `luma.oled` và bật I2C trong `raspi-config`.)*

### B. Kiểm thử nhanh phần cứng (`test/`)
Chạy trực tiếp trên Raspberry Pi 4 để kiểm tra từng khối mạch sau khi hàn:
```bash
# Kiểm tra 4 động cơ (TB6612FNG)
python test/4b.py

# Kiểm tra 2 cảm biến siêu âm HC-SR04
python test/hc.py

# Kiểm tra cảm biến dò line 3 kênh
python test/li.py

# Kiểm tra dò line + hiển thị OLED 1.3"
python test/lio.py

# Kiểm tra gộp dò line + 2x HC-SR04 + OLED 1.3"
python test/k4b.py
```

### C. Chạy hệ thống điều khiển chính (`code/python/`)
```bash
cd code/python
python test_all_motors.py      # Kiểm thử cả 4 động cơ
python auto_drive.py           # Chạy chế độ tự lái tránh vật cản
```

### D. Điều khiển trực tuyến qua Web Dashboard (`code/website/`)
```bash
cd code/website
python server.py
```
Truy cập qua trình duyệt:
- Trên máy tính: `http://localhost:8080`
- Trên điện thoại / thiết bị cùng mạng WiFi: `http://<IP_RASPBERRY_PI>:8080`
