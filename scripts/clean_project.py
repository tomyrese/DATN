import os
import stat
import shutil
import glob

def _on_rm_error(func, path, exc_info):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except Exception:
        pass

def safe_remove_file(filepath):
    try:
        if os.path.exists(filepath) and os.path.isfile(filepath):
            os.chmod(filepath, stat.S_IWRITE)
            os.remove(filepath)
            print(f"Removed file: {filepath}")
            return True
    except Exception as e:
        print(f"Error removing {filepath}: {e}")
    return False

def safe_remove_dir(dirpath):
    try:
        if os.path.exists(dirpath) and os.path.isdir(dirpath):
            shutil.rmtree(dirpath, onerror=_on_rm_error)
            print(f"Removed directory: {dirpath}")
            return True
    except Exception as e:
        print(f"Error removing directory {dirpath}: {e}")
    return False

def main():
    root = os.path.abspath('.')
    print(f"=== Deep Clean Project in: {root} ===")

    removed_files = 0
    removed_dirs = 0

    # 1. Clean temporary, obsolete 1-layer, and duplicate files in root
    patterns = [
        'drc_*.json',
        'erc_*.json',
        '*.rpt',
        '*.log',
        '*.bak',
        '*.kicad_pcb-bak',
        '*.kicad_sch-bak',
        '*.lck',
        '~*.lck',
        'temp_*',
        'test*',
        'Pi4_Robot_Carrier_1Layer.*',
        'Pi4_Robot_Carrier_2Layer.*',
        'Pi4_Robot_Carrier_Panel_*',
    ]
    for pat in patterns:
        for f in glob.glob(os.path.join(root, pat)):
            if safe_remove_file(f):
                removed_files += 1

    obsolete_root_files = [
        'debug.log',
        'compact_pads.json',
        'project_netlist.net',
        'project_netlist_check.net',
        'Pi4_Robot_Carrier_BOM.html',
        'robot_electronics_clean_unrouted.kicad_pcb',
        'robot_electronics_clean_unrouted.kicad_prl',
        'robot_electronics_backup_clean.kicad_pcb',
    ]
    for f in obsolete_root_files:
        if safe_remove_file(os.path.join(root, f)):
            removed_files += 1

    # 2. Clean unnecessary / obsolete directories
    obsolete_dirs = [
        os.path.join(root, '.history'),
        os.path.join(root, 'logs'),
        os.path.join(root, 'archive_docs'),
        os.path.join(root, 'pdf_lam_mach'),
        os.path.join(root, 'prompts'),
        os.path.join(root, 'skills'),
        os.path.join(root, 'constraints'),
        os.path.join(root, 'scripts', '__pycache__'),
        os.path.join(root, 'code', 'python', '__pycache__'),
        os.path.join(root, 'code', 'website', '__pycache__'),
        os.path.join(root, 'extracted_imgs', 'pptx_rendered_slides'),
        os.path.join(root, 'extracted_imgs', 'block_diagrams'),
        os.path.join(root, 'extracted_imgs', 'flowcharts'),
    ]
    for d in obsolete_dirs:
        if safe_remove_dir(d):
            removed_dirs += 1

    # 3. Keep only active 2-layer PCB renders in extracted_imgs/
    keep_imgs = {
        'pcb_2layer_routed.png',
        'pcb_2layer_routed_3d_top.png',
        'pcb_2layer_routed_3d_bottom.png',
        'pcb_2layer_routed_3d_iso.png',
    }
    imgs_dir = os.path.join(root, 'extracted_imgs')
    if os.path.exists(imgs_dir):
        for item in os.listdir(imgs_dir):
            item_path = os.path.join(imgs_dir, item)
            if os.path.isfile(item_path) and item not in keep_imgs:
                if safe_remove_file(item_path):
                    removed_files += 1

    # 4. Keep only the 3 active 2-layer scripts in scripts/
    keep_scripts = {
        'build_and_route_optimal_2layer.py',
        'render_2layer_routed.py',
        'clean_project.py',
    }
    scripts_dir = os.path.join(root, 'scripts')
    if os.path.exists(scripts_dir):
        for item in os.listdir(scripts_dir):
            item_path = os.path.join(scripts_dir, item)
            if os.path.isfile(item_path) and item not in keep_scripts:
                if safe_remove_file(item_path):
                    removed_files += 1

    # 5. Clean unused footprints in libraries/robot_electronics.pretty/
    keep_footprints = {
        'CP_Radial_D8.0mm_P3.50mm.kicad_mod',
        'Fuseholder_Blade_Mini_Keystone_3568.kicad_mod',
        'Module_TB6612FNG_Breakout.kicad_mod',
        'PinSocket_2x20_P2.54mm_Vertical.kicad_mod',
        'R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal.kicad_mod',
        'Sensor_HC_SR04.kicad_mod',
        'Sensor_Line_TCRT5000_3CH.kicad_mod',
        'Sensor_OLED_1.3.kicad_mod',
        'TerminalBlock_Phoenix_MKDS-1,5-2-5.08.kicad_mod',
        'TerminalBlock_Phoenix_MKDS-1,5-4-5.08.kicad_mod',
    }
    pretty_dir = os.path.join(root, 'libraries', 'robot_electronics.pretty')
    if os.path.exists(pretty_dir):
        for item in os.listdir(pretty_dir):
            item_path = os.path.join(pretty_dir, item)
            if os.path.isfile(item_path) and item not in keep_footprints:
                if safe_remove_file(item_path):
                    removed_files += 1

    print(f"\nDeep Cleanup Complete:")
    print(f"  - Deleted {removed_files} unnecessary files")
    print(f"  - Deleted {removed_dirs} unnecessary directories")

if __name__ == '__main__':
    main()
