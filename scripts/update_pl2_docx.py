"""
Update PL2_Robot_TuHanh_Pi44.docx:
1. Remove all references to autonomous pathfinding / BFS ("tìm đường ngắn nhất BFS",
   "lập lộ trình ngắn nhất BFS (14 nút, 13 cạnh)", BFS row in abbreviations table)
   and accurately describe the pre-programmed fixed route map ("bản đồ tuyến đường
   đã lập trình sẵn").
2. Update all PCB specifications from Rev 17.0 (78.50 x 50.50 mm, 19 vias, wrong F1/D1
   pitches) to Rev 18.0 (100.00 x 70.00 mm, 15 vias, verified real-world footprints,
   full 3D models, 0 courtyard overlaps, 0 DRC violations).
3. Replace Hình 3.3 (media/image13.png) with the new 2D routed 100x70mm PCB image and
   Hình 3.4 (media/image14.png) with the new full-3D isometric render.
"""
import os
import re
import shutil
import zipfile
import xml.etree.ElementTree as ET

PROJECT_DIR = r"d:\Study\DATN"
SRC_DOCX = os.path.join(PROJECT_DIR, "PL2_Robot_TuHanh_Pi44.docx")
TMP_DOCX = os.path.join(PROJECT_DIR, "PL2_Robot_TuHanh_Pi44_tmp.docx")
REV18_DOCX = os.path.join(PROJECT_DIR, "PL2_Robot_TuHanh_Pi44_Rev18.docx")

IMG_2D = os.path.join(PROJECT_DIR, "extracted_imgs", "pcb_2layer_routed.png")
IMG_3D = os.path.join(PROJECT_DIR, "images", "pcb_2layer_routed_3d_iso.png")

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NS}}}"


def get_p_text(p_el):
    return "".join(t.text or "" for t in p_el.findall(f".//{W}t"))


def set_p_text_preserving_style(p_el, new_text):
    """
    Replace text inside a paragraph while preserving the paragraph properties (<w:pPr>)
    and the first text run's formatting (<w:rPr>), and keeping any non-text elements
    (like TOC page number tabs/fields if untouched — only call this on plain prose paragraphs).
    """
    runs = p_el.findall(f"{W}r")
    first_t = None
    for r in runs:
        for t in r.findall(f"{W}t"):
            if first_t is None:
                first_t = t
                t.text = new_text
                t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            else:
                t.text = ""
    if first_t is None:
        r = ET.SubElement(p_el, f"{W}r")
        t = ET.SubElement(r, f"{W}t")
        t.text = new_text
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")


def replace_in_paragraph_runs(p_el, old_sub, new_sub):
    """
    Replace `old_sub` with `new_sub` inside a paragraph even if split across runs,
    while preserving Word fields/tabs/page numbers when old_sub is a single-run match.
    """
    # Fast path: check individual <w:t> elements first (preserves TOC tabs/page numbers!)
    changed = False
    for t in p_el.findall(f".//{W}t"):
        if t.text and old_sub in t.text:
            t.text = t.text.replace(old_sub, new_sub)
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            changed = True
    if changed:
        return True

    # Fallback: span across runs (only for paragraphs without complex fields)
    full = get_p_text(p_el)
    if old_sub in full:
        # Check if paragraph has fldChar or tab (e.g. TOC)
        if p_el.findall(f".//{W}fldChar") or p_el.findall(f".//{W}tab"):
            # Replace across contiguous non-field runs
            ts = p_el.findall(f".//{W}t")
            # Merge adjacent text runs greedily until match found
            for i in range(len(ts)):
                acc = ""
                for j in range(i, len(ts)):
                    acc += ts[j].text or ""
                    if old_sub in acc:
                        replaced = acc.replace(old_sub, new_sub, 1)
                        ts[i].text = replaced
                        ts[i].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                        for k in range(i + 1, j + 1):
                            ts[k].text = ""
                        return True
        else:
            set_p_text_preserving_style(p_el, full.replace(old_sub, new_sub))
            return True
    return False


def update_docx():
    with zipfile.ZipFile(SRC_DOCX, "r") as zin:
        doc_xml = zin.read("word/document.xml")
        all_files = {name: zin.read(name) for name in zin.namelist()}

    # Register every namespace prefix from the original document.xml so serialization is 100% Word-compatible
    doc_str = doc_xml.decode("utf-8")
    for prefix, uri in re.findall(r'xmlns:([a-zA-Z0-9_]+)="([^"]+)"', doc_str[:4000]):
        ET.register_namespace(prefix, uri)

    root = ET.fromstring(doc_xml)

    # Build parent map for safe row deletion
    parent_map = {child: parent for parent in root.iter() for child in parent}

    # 1. Remove the BFS row from the abbreviations table
    removed_bfs_rows = 0
    for tr in list(root.findall(f".//{W}tr")):
        row_txt = "".join(t.text or "" for t in tr.findall(f".//{W}t")).strip()
        if row_txt.startswith("BFS") and "Breadth-First Search" in row_txt:
            parent = parent_map.get(tr)
            if parent is not None:
                parent.remove(tr)
                removed_bfs_rows += 1
    print(f"Removed BFS table rows: {removed_bfs_rows}")

    # 2. Exact paragraph-level rewrites for navigation (no auto-pathfinding, pre-programmed map) & PCB Rev 18.0
    replacements = [
        # Navigation / Pre-programmed map fixes (remove ALL BFS & auto-pathfinding)
        (
            "để thực hiện bám vạch, tìm đường ngắn nhất (BFS) và né tránh vật cản",
            "để thực hiện bám vạch theo bản đồ tuyến đường đã lập trình sẵn và né tránh vật cản",
        ),
        (
            "Giới hạn bài toán: Không đi sâu vào các bài toán phức tạp như lập bản đồ tự động toàn không gian trung tâm thương mại hay xử lý ngôn ngữ tự nhiên nâng cao.",
            "Giới hạn bài toán: Không đi sâu vào các bài toán phức tạp như lập bản đồ tự động (SLAM), thuật toán tự động tìm đường hay xử lý ngôn ngữ tự nhiên nâng cao; hệ thống vận hành theo bản đồ tuyến đường đã được lập trình sẵn trên mặt bằng tầng 1.",
        ),
        (
            "kết hợp thuật toán tìm đường ngắn nhất BFS trên sơ đồ 14 điểm của mặt bằng tầng 1, bám vạch 3 kênh TCRT5000 và né tránh vật cản nhiều mức",
            "kết hợp điều khiển bám vạch 3 kênh TCRT5000 di chuyển theo bản đồ tuyến đường đã lập trình sẵn trên mặt bằng tầng 1 và né tránh vật cản nhiều mức",
        ),
        (
            "thuật toán bám vạch/tìm đường BFS",
            "thuật toán bám vạch theo bản đồ tuyến đường lập trình sẵn",
        ),
        (
            "bám vạch 3 kênh TCRT5000, tìm đường ngắn nhất BFS",
            "bám vạch 3 kênh TCRT5000 theo bản đồ tuyến đường lập trình sẵn",
        ),
        (
            "Bộ điều hướng tự hành 20 Hz: lập lộ trình ngắn nhất BFS (14 nút, 13 cạnh), bám vạch TCRT5000, khớp ngã rẽ 1-1-1 & né vật cản đa bước",
            "Bộ điều hướng bám vạch 20 Hz: vận hành theo bản đồ tuyến đường đã lập trình sẵn trên mặt bằng tầng 1, bám vạch TCRT5000, nhận diện ngã rẽ 1-1-1 & né vật cản đa bước",
        ),

        # Detailed PCB 3.1.2 description update (Rev 18.0, real footprints, 3D models, 0 courtyard overlaps)
        (
            "Bo mạch được thiết kế trên phần mềm KiCad 10 theo chuẩn mạch in 2 lớp mạ xuyên lỗ (vật liệu FR4 dày 1.6 mm, đồng 1 oz) với kích thước 78.50 × 50.50 mm (diện tích 3.964 mm²). Toàn bộ 22 hạng mục linh kiện đều chuẩn hóa kích thước lỗ khoan và pad theo thông số thực tế (domino bắt vít 5.08 mm cho khối nguồn và động cơ với lỗ 1.3 mm / pad 2.3 mm; header tín hiệu 2.54 mm với lỗ 1.0 mm / pad 1.6 mm; tụ gốm 100nF với lỗ 0.8 mm / pad 1.5 mm; kèm 4 lỗ bắt ốc M2.5 tại 4 góc). Mạch gồm 146 đoạn mạch lớp trên (F.Cu), 81 đoạn mạch lớp dưới (B.Cu), 19 lỗ chuyển lớp (via), không dùng dây câu jumper và toàn bộ góc rẽ được vát tù 135° (0 góc vuông 90°).",
            "Bo mạch được thiết kế trên phần mềm KiCad 10 theo chuẩn mạch in 2 lớp mạ xuyên lỗ (vật liệu FR4 dày 1.6 mm, đồng 1 oz, phiên bản Rev 18.0) với kích thước 100.00 × 70.00 mm (diện tích 7.000 mm²). Toàn bộ 22 hạng mục linh kiện đều được chuẩn hóa chính xác vị trí chân, khoảng cách bước chân (pitch), đường kính lỗ khoan, kích thước pad, vùng bao vật lý (courtyard) và gắn đầy đủ mô hình 3D (.step và .wrl) theo đúng linh kiện thực tế: domino bắt vít 5.08 mm cho khối nguồn và động cơ (lỗ 1.30 mm / pad 2.60 mm); đế cầu chì Mini Blade Keystone 3568 gồm 4 chân kép 9.92×3.40 mm (lỗ 1.78 mm / pad 2.78 mm); diode 1N5408 DO-201AD bước chân ngang 15.24 mm (lỗ 1.60 mm / pad 3.20 mm); tụ hóa 470µF bước chân 3.50 mm và tụ gốm 100nF bước chân 5.00 mm (lỗ 0.80 mm / pad 1.60 mm); header/socket 2.54 mm và module TB6612FNG khoảng cách 2 hàng 15.24 mm (lỗ 1.00 mm / pad 1.70 mm); kèm 4 lỗ bắt ốc M2.5 đường kính 2.70 mm tại 4 góc. Mạch gồm 160 đoạn mạch lớp trên (F.Cu), 81 đoạn mạch lớp dưới (B.Cu), 15 lỗ chuyển lớp (via), không dùng dây câu jumper, 0 chồng lấn courtyard và toàn bộ góc rẽ được vát tù 135° (0 góc vuông 90°, 0 lỗi DRC).",
        ),

        # BOM updates for D1, F1, H1-H4
        (
            "Khối nguồn: Diode chống ngược cực bảo vệ mạch (làm nổ cầu chì F1 nếu cắm ngược Pin)",
            "Khối nguồn: Diode chống ngược cực bảo vệ mạch (làm nổ cầu chì F1 nếu cắm ngược Pin; DO-201AD Pitch 15.24mm, lỗ khoan 1.60mm)",
        ),
        (
            "Khối nguồn: Đế cầu chì 7.5A công suất (Pitch 5.08mm, lỗ khoan 1.30mm)",
            "Khối nguồn: Đế cầu chì Mini Blade 7.5A Keystone 3568 (4 chân kép 9.92×3.40mm, lỗ khoan 1.78mm)",
        ),
        (
            "Cơ khí: 4 lỗ bắt ốc cố định M2.5 tại 4 góc bo mạch chuẩn 78.5×50.5mm",
            "Cơ khí: 4 lỗ bắt ốc cố định M2.5 tại 4 góc bo mạch chuẩn 100.0×70.0mm (lỗ khoan 2.70mm)",
        ),

        # Progress table & summaries
        (
            "robot_electronics.kicad_pcb (19 via, phủ đồng GND mặt dưới, 0 lỗi DRC)",
            "robot_electronics.kicad_pcb (Rev 18.0, 15 via, phủ đồng GND mặt dưới, đủ 3D model, 0 lỗi DRC)",
        ),
        (
            "độ rộng đường mạch 0.60 – 1.80 mm",
            "độ rộng đường mạch 0.60 – 2.00 mm",
        ),
        (
            "độ rộng dây 0.60 – 1.80 mm",
            "độ rộng dây 0.60 – 2.00 mm",
        ),
        (
            "19 via",
            "15 via",
        ),
        (
            "78.50 × 50.50 mm",
            "100.00 × 70.00 mm",
        ),
        (
            "78.5×50.5mm",
            "100.0×70.0mm",
        ),
    ]

    paras = root.findall(f".//{W}p")
    hit_counts = {}
    for old_s, new_s in replacements:
        cnt = 0
        for p_el in paras:
            if replace_in_paragraph_runs(p_el, old_s, new_s):
                cnt += 1
        hit_counts[old_s[:55]] = cnt

    print("\nReplacement summary:")
    for k, v in hit_counts.items():
        print(f"  [{v:2d}x] {k}...")

    # 3. Replace embedded PCB 2D (image13.png) and 3D (image14.png) images
    with open(IMG_2D, "rb") as f:
        all_files["word/media/image13.png"] = f.read()
    with open(IMG_3D, "rb") as f:
        all_files["word/media/image14.png"] = f.read()
    print(f"\nReplaced word/media/image13.png ({len(all_files['word/media/image13.png'])} bytes)")
    print(f"Replaced word/media/image14.png ({len(all_files['word/media/image14.png'])} bytes)")

    all_files["word/document.xml"] = ET.tostring(root, xml_declaration=True, encoding="UTF-8")

    with zipfile.ZipFile(TMP_DOCX, "w", zipfile.ZIP_DEFLATED) as zout:
        for name, data in all_files.items():
            zout.writestr(name, data)

    shutil.move(TMP_DOCX, SRC_DOCX)
    shutil.copy2(SRC_DOCX, REV18_DOCX)
    print(f"\nUpdated {SRC_DOCX} and created {REV18_DOCX}!")


if __name__ == "__main__":
    update_docx()
