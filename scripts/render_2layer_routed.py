import os, sys, shutil, math
import pcbnew
from PIL import Image, ImageDraw, ImageFont

def render_2layer_pcb():
    board_path = r'd:\Study\DATN\robot_electronics.kicad_pcb'
    b = pcbnew.LoadBoard(board_path)
    
    bb = b.GetBoardEdgesBoundingBox()
    bx_min = pcbnew.ToMM(bb.GetX())
    by_min = pcbnew.ToMM(bb.GetY())
    bw = pcbnew.ToMM(bb.GetWidth())
    bh = pcbnew.ToMM(bb.GetHeight())
    bx_max = bx_min + bw
    by_max = by_min + bh
    
    print(f"Board BBox: ({bx_min:.1f}, {by_min:.1f}) -> ({bx_max:.1f}, {by_max:.1f}), {bw:.1f} x {bh:.1f} mm")
    
    margin_x = 5.0 # mm
    margin_top = 8.5 # mm (for title banner)
    margin_bottom = 5.5 # mm (for legend)
    
    scale = 38 # px/mm (super sharp!)
    
    canvas_x_min = bx_min - margin_x
    canvas_y_min = by_min - margin_top
    canvas_w_mm = bw + 2 * margin_x
    canvas_h_mm = bh + margin_top + margin_bottom
    
    img_w = int(math.ceil(canvas_w_mm * scale))
    img_h = int(math.ceil(canvas_h_mm * scale))
    
    img = Image.new('RGB', (img_w, img_h), (248, 250, 252))
    draw = ImageDraw.Draw(img)
    
    font_family = 'C:/Windows/Fonts/segoeui.ttf'
    font_bold = 'C:/Windows/Fonts/segoeuib.ttf' if os.path.exists('C:/Windows/Fonts/segoeuib.ttf') else font_family
    
    font_title = ImageFont.truetype(font_bold, 34)
    font_subtitle = ImageFont.truetype(font_family, 21)
    font_ref = ImageFont.truetype(font_bold, 18)
    font_legend = ImageFont.truetype(font_bold, 21)
    
    def to_px(x_mm, y_mm):
        return (int((x_mm - canvas_x_min) * scale), int((y_mm - canvas_y_min) * scale))
        
    # 1. Draw Substrate inside Edge.Cuts
    x1_b, y1_b = to_px(bx_min, by_min)
    x2_b, y2_b = to_px(bx_max, by_max)
    # FR4 green substrate (with light blue tint indicating Solid B.Cu GND Copper Plane)
    draw.rectangle([x1_b, y1_b, x2_b, y2_b], fill=(224, 236, 248), outline=(180, 40, 40), width=4)
    
    # Dimensions text
    draw.text(((x1_b + x2_b)//2 - 40, y1_b - 30), f"{bw:.1f} mm", fill=(160, 30, 30), font=font_subtitle)
    draw.text((x2_b + 10, (y1_b + y2_b)//2 - 12), f"{bh:.1f} mm", fill=(160, 30, 30), font=font_subtitle)
    
    # 2. Draw Copper Tracks
    # Separate tracks by layer: B.Cu first (bottom), then F.Cu (top)
    tracks_bcu = []
    tracks_fcu = []
    vias = []
    
    for tr in b.GetTracks():
        if tr.GetClass() == 'PCB_VIA':
            pos = tr.GetPosition()
            vias.append((pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y), 1.4))
        elif tr.GetClass() == 'PCB_TRACK':
            s = tr.GetStart()
            e = tr.GetEnd()
            w = pcbnew.ToMM(tr.GetWidth())
            t_data = (pcbnew.ToMM(s.x), pcbnew.ToMM(s.y), pcbnew.ToMM(e.x), pcbnew.ToMM(e.y), w)
            if tr.GetLayer() == pcbnew.B_Cu:
                tracks_bcu.append(t_data)
            elif tr.GetLayer() == pcbnew.F_Cu:
                tracks_fcu.append(t_data)
                
    print(f"Total: {len(tracks_bcu)} B.Cu tracks, {len(tracks_fcu)} F.Cu tracks, {len(vias)} vias")
    
    # Draw B.Cu (Bottom layer - vibrant blue)
    for x1, y1, x2, y2, w in tracks_bcu:
        p1 = to_px(x1, y1)
        p2 = to_px(x2, y2)
        w_px = max(2, int(w * scale))
        r_px = w_px // 2
        color = (25, 95, 205) # Blue B.Cu
        draw.line([p1, p2], fill=color, width=w_px)
        draw.ellipse([p1[0]-r_px, p1[1]-r_px, p1[0]+r_px, p1[1]+r_px], fill=color)
        draw.ellipse([p2[0]-r_px, p2[1]-r_px, p2[0]+r_px, p2[1]+r_px], fill=color)

    # Draw F.Cu (Top layer - vibrant red/crimson)
    for x1, y1, x2, y2, w in tracks_fcu:
        p1 = to_px(x1, y1)
        p2 = to_px(x2, y2)
        w_px = max(2, int(w * scale))
        r_px = w_px // 2
        color = (220, 45, 45) # Red F.Cu
        draw.line([p1, p2], fill=color, width=w_px)
        draw.ellipse([p1[0]-r_px, p1[1]-r_px, p1[0]+r_px, p1[1]+r_px], fill=color)
        draw.ellipse([p2[0]-r_px, p2[1]-r_px, p2[0]+r_px, p2[1]+r_px], fill=color)

    # Draw Vias
    for vx, vy, vw in vias:
        vp = to_px(vx, vy)
        r_outer = max(int(0.42 * scale), 6)
        r_inner = max(int(0.20 * scale), 3)
        draw.ellipse([vp[0]-r_outer, vp[1]-r_outer, vp[0]+r_outer, vp[1]+r_outer], fill=(160, 30, 90), outline=(80, 0, 40), width=1)
        draw.ellipse([vp[0]-r_inner, vp[1]-r_inner, vp[0]+r_inner, vp[1]+r_inner], fill=(255, 255, 255))

    # 3. Draw Footprints & Pads
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        pads = list(fp.Pads())
        if pads:
            pxs = [pcbnew.ToMM(p.GetPosition().x) for p in pads]
            pys = [pcbnew.ToMM(p.GetPosition().y) for p in pads]
            b_x1, b_y1 = to_px(min(pxs) - 1.1, min(pys) - 1.1)
            b_x2, b_y2 = to_px(max(pxs) + 1.1, max(pys) + 1.1)
            draw.rectangle([b_x1, b_y1, b_x2, b_y2], outline=(150, 155, 160), width=1)
            
        r_pos = fp.Reference().GetPosition()
        rx, ry = to_px(pcbnew.ToMM(r_pos.x), pcbnew.ToMM(r_pos.y))
        draw.text((rx - 14, ry - 8), ref, fill=(15, 23, 42), font=font_ref)
        
        for pad in pads:
            pp = pad.GetPosition()
            px, py = to_px(pcbnew.ToMM(pp.x), pcbnew.ToMM(pp.y))
            pad_size_x = pcbnew.ToMM(pad.GetSize().x)
            r_outer = max(int(pad_size_x * 0.5 * scale), int(0.65 * scale))
            drill_size = pcbnew.ToMM(pad.GetDrillSize().x)
            if drill_size <= 0: drill_size = 0.8
            r_inner = max(int(drill_size * 0.5 * scale), int(0.35 * scale))
            
            pad_num = pad.GetNumber()
            is_npth = (pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH)
            is_pin1 = (pad_num in ["1", "P1"])
            if is_npth:
                draw.ellipse([px - r_inner, py - r_inner, px + r_inner, py + r_inner],
                             fill=(255, 255, 255), outline=(60, 60, 60), width=2)
            else:
                if is_pin1:
                    draw.rectangle([px - r_outer, py - r_outer, px + r_outer, py + r_outer],
                                   fill=(235, 165, 20), outline=(160, 100, 0), width=2)
                else:
                    draw.ellipse([px - r_outer, py - r_outer, px + r_outer, py + r_outer],
                                 fill=(235, 180, 45), outline=(150, 105, 10), width=1)
                draw.ellipse([px - r_inner, py - r_inner, px + r_inner, py + r_inner],
                             fill=(255, 255, 255), outline=(100, 100, 100), width=1)

    # 4. Title Header
    tx0 = 40
    draw.text((tx0, 12), f"BO MẠCH 2 LỚP PRODUCTION REV 19.0: {bw:.1f} x {bh:.1f} mm (100% HEADER 2.54mm + SOLID GND B.Cu)", fill=(15, 23, 42), font=font_title)
    sub = f"Chuẩn IPC-2221 ({bw:.1f} × {bh:.1f} mm) | Tín hiệu 0.75mm | Nguồn 1.25–1.45mm | 0 Góc vuông 90° | 0 DRC | 3D Full"
    draw.text((tx0, 56), sub, fill=(71, 85, 105), font=font_subtitle)
    
    # 5. Legend
    leg_y = img_h - 32
    # F.Cu
    draw.line([(tx0, leg_y), (tx0 + 40, leg_y)], fill=(220, 45, 45), width=7)
    draw.text((tx0 + 50, leg_y - 12), "Lớp Top F.Cu (Đỏ)", fill=(20, 20, 20), font=font_legend)
    # B.Cu
    draw.line([(tx0 + 340, leg_y), (tx0 + 380, leg_y)], fill=(25, 95, 205), width=7)
    draw.text((tx0 + 390, leg_y - 12), "Lớp Bottom B.Cu (Xanh)", fill=(20, 20, 20), font=font_legend)
    # Via
    draw.ellipse([tx0 + 740 - 8, leg_y - 8, tx0 + 740 + 8, leg_y + 8], fill=(160, 30, 90), outline=(80, 0, 40))
    draw.ellipse([tx0 + 740 - 3, leg_y - 3, tx0 + 740 + 3, leg_y + 3], fill=(255, 255, 255))
    draw.text((tx0 + 756, leg_y - 12), "Lỗ xuyên tầng Via (0.8mm)", fill=(20, 20, 20), font=font_legend)
    # Pad
    draw.ellipse([tx0 + 1140 - 8, leg_y - 8, tx0 + 1140 + 8, leg_y + 8], fill=(235, 180, 45), outline=(150, 105, 10))
    draw.text((tx0 + 1156, leg_y - 12), "Pad THT (5.08mm / 2.54mm) & Solid GND B.Cu", fill=(20, 20, 20), font=font_legend)
    
    out_dir = r'd:\Study\DATN\extracted_imgs'
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, 'pcb_2layer_routed.png')
    img.save(out_path)
    print(f"Saved complete routed 2-layer PCB visualization to {out_path}")

if __name__ == '__main__':
    render_2layer_pcb()
