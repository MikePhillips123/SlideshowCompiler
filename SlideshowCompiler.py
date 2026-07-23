from dearpygui.dearpygui import *
import dearpygui.dearpygui as dpg
import os
import sys
from tkinter import filedialog, Tk
from datetime import datetime
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

###### CONFIGURATION ######

if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(__file__)
RESOURCE_DIR = os.path.join(BASE_DIR, "resources")
OUTPUT_DIR = os.path.join(BASE_DIR, "Output")
SETTINGS_FILE = os.path.join(BASE_DIR, "Settings.txt")
theme_counter = 0
analysis_running = False
last_selected_path = None
last_frame_hash = None
video_tag = "video_file_name"
path_tag = "video_file_path"
preview_rotation = 0

SETTINGS_DEFAULTS = {
    "text_y_pos": (0, None, None),
    "text_x_pos": (0, None, None),
    "font_size_input": (20, 1, None),
    "font_thickness_input": (0, 0, None),
    "color_r_input_1": (255, 0, 255),
    "color_g_input_1": (255, 0, 255),
    "color_b_input_1": (255, 0, 255),
    "draw_bg_checkbox": (True, None, None),
    "color_r_input_2": (0, 0, 255),
    "color_g_input_2": (0, 0, 255),
    "color_b_input_2": (0, 0, 255),
    "draw_text_checkbox": (True, None, None),
    "num_images": (10, 1, None),
    "time_increment": (5, 1, None),
    "start_time_input": (5, 0, None),
    "zoom_x": (0, 0, None),
    "zoom_y": (0, 0, None),
    "zoom_size": (100, 1, None),
    "img_duration": (1, 1, 5),
    "output_format": ("GIF", None, None),
    "txt_suffix": ("s", None, None),
}

###### FILE HANDLING ######

def log(msg):
    if dpg.does_item_exist("log_window"):
        dpg.add_text(msg, parent="log_window", wrap=750)
    print(msg)

def save_log_to_file():
    try:
        log_lines = []
        children = dpg.get_item_children("log_window", 1)
        if children:
            for child in children:
                text = dpg.get_value(child)
                log_lines.append(text)

        if not log_lines:
            print("[INFO] No logs to save.")
            return

        log_dir = os.path.join(BASE_DIR, "Log")
        os.makedirs(log_dir, exist_ok=True)

        timestamp = datetime.now().strftime("Log [%d-%m-%y] [%H.%M].txt")
        log_path = os.path.join(log_dir, timestamp)

        with open(log_path, "w", encoding="utf-8") as f:
            for line in log_lines:
                f.write(line + "\n")

        log(f"[INFO] Log saved to {log_path}")
    except Exception as e:
        log(f"[ERROR] Failed to save log: {e}")

def save_settings():
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            for tag, (default, _, _) in SETTINGS_DEFAULTS.items():
                if not dpg.does_item_exist(tag):
                    continue
                value = dpg.get_value(tag)

                # Format cleanly: avoid "10.0" for integers
                if isinstance(value, float) and value.is_integer():
                    value_str = str(int(value))
                elif isinstance(value, bool):
                    value_str = "1" if value else "0"
                else:
                    value_str = str(value)

                f.write(f"{tag}={value_str}\n")

        log(f"[✓] Settings saved to {SETTINGS_FILE}")
    except Exception as e:
        log(f"[ERROR] Failed to save settings: {e}")

def load_settings():
    if not os.path.isfile(SETTINGS_FILE):
        log("[INFO] No settings file found, using defaults.")
        return
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            for line in f:
                if "=" not in line:
                    continue
                tag, val = line.strip().split("=", 1)
                if not dpg.does_item_exist(tag):
                    continue
                default, min_val, max_val = SETTINGS_DEFAULTS.get(tag, (None,None,None))

                # Cast booleans properly
                if isinstance(default, bool):
                    value = (val.lower() in ("true", "1"))
                # Cast floats vs ints
                elif isinstance(default, float):
                    value = float(val)
                elif isinstance(default, int):
                    try:
                        value = int(val)
                    except ValueError:
                        value = int(float(val))  # handles "10.0"
                else:
                    value = val

                # Clamp if needed
                if min_val is not None:
                    value = max(min_val, value)
                if max_val is not None:
                    value = min(max_val, value)

                dpg.set_value(tag, value)
        log(f"[✓] Settings loaded from {SETTINGS_FILE}")
        update_runtime_summary()
    except Exception as e:
        log(f"[ERROR] Failed to load settings: {e}")

def reset_settings():
    try:
        for tag, (default, _, _) in SETTINGS_DEFAULTS.items():
            if dpg.does_item_exist(tag):
                dpg.set_value(tag, default)
        log("[✓] Settings reset to defaults.")
        update_video_preview()
        update_runtime_summary()
    except Exception as e:
        log(f"[ERROR] Failed to reset settings: {e}")

###### IMAGE CREATION ######

def draw_text_on_image(cv_img, text, bg_color=(255,255,255), text_color=(0,0,0), font_size=20, thickness=1, offset_x=0, offset_y=0, align="center", margin=5):

    pil_img = Image.fromarray(cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(pil_img)

    try:
        font = ImageFont.truetype("arial.ttf", font_size)
    except IOError:
        font = ImageFont.load_default()

    # Measure text
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=thickness)
    text_w, text_h = bbox[2] - bbox[0], bbox[3] - bbox[1]

    # Default position: bottom center
    if align == "center":
        x = (cv_img.shape[1] - text_w) // 2
    elif align == "left":
        x = margin
    elif align == "right":
        x = cv_img.shape[1] - text_w - margin
    else:
        x = 0
    y = cv_img.shape[0] - text_h - margin

    # Apply offsets
    x += offset_x
    y -= offset_y

    # Only draw background if checkbox enabled
    if dpg.get_value("draw_bg_checkbox"):
        bbox = draw.textbbox((x, y), text, font=font, stroke_width=thickness)
        rect_x1, rect_y1, rect_x2, rect_y2 = bbox
        padding = 4
        draw.rectangle((rect_x1 - padding, rect_y1 - padding, rect_x2 + padding, rect_y2 + padding), fill=bg_color)

    # Only draw text if checkbox enabled
    if dpg.get_value("draw_text_checkbox"):
        draw.text((x, y), text, font=font, fill=text_color, stroke_width=thickness, stroke_fill=text_color)

    return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

###### PREVIEW HANDLING ######

def clamp_and_update(tag, min_val=None, max_val=None):
    clamp_value(tag, min_val, max_val)
    update_video_preview()

def clamp_value(tag, min_val=None, max_val=None):
    """Clamp value of a DearPyGui widget to [min_val, max_val]."""
    value = dpg.get_value(tag)
    try:
        # Force float to allow decimal steps
        val = float(value)
    except Exception:
        return  # ignore if widget is empty or invalid

    clamped = val
    if min_val is not None:
        clamped = max(min_val, clamped)
    if max_val is not None:
        clamped = min(max_val, clamped)

    if clamped != val:
        dpg.set_value(tag, clamped)

def update_color_and_preview(sender, app_data, user_data):
    update_color_preview(sender, app_data, user_data)
    update_video_preview()

def update_video_preview():
    try:
        video_path = dpg.get_value("video_file_path")
        if not os.path.isfile(video_path):
            log("[ERROR] No valid video file selected.")
            return

        start_time = dpg.get_value("start_time_input")
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            log("[ERROR] Cannot open video file.")
            return

        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        duration = total_frames / fps if fps > 0 else 0

        if start_time < 0 or start_time > duration:
            log(f"[ERROR] Start time {start_time:.1f}s is out of bounds (0–{duration:.1f}s).")
            return

        frame_number = int(start_time * fps)
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_number)

        log(f"[DEBUG] Seeking to frame {frame_number} of {int(total_frames)} at {fps:.2f} fps")

        ret, frame = cap.read()
        cap.release()
        if not ret:
            log(f"[ERROR] Could not read frame at {start_time:.1f}s.")
            return

        # Apply manual rotation
        if preview_rotation == 90:
            frame = cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
        elif preview_rotation == 180:
            frame = cv2.rotate(frame, cv2.ROTATE_180)
        elif preview_rotation == 270:
            frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)

        frame_height, frame_width = frame.shape[:2]

        global last_frame_hash
        frame_hash = hash(frame.tobytes())
        log("[DEBUG] Frame has changed." if frame_hash != last_frame_hash else "[DEBUG] Frame has not changed!")
        last_frame_hash = frame_hash

        # Resize frame to fit within preview area, maintaining aspect ratio
        PREVIEW_MAX_WIDTH = 400
        PREVIEW_MAX_HEIGHT = 400

        max_width = PREVIEW_MAX_WIDTH
        max_height = PREVIEW_MAX_HEIGHT
        orig_h, orig_w = frame.shape[:2]
        scale_w = max_width / orig_w
        scale_h = max_height / orig_h
        scale = min(scale_w, scale_h, 1.0)

        new_width = int(orig_w * scale)
        new_height = int(orig_h * scale)
        resized = cv2.resize(frame, (new_width, new_height))

        # Convert to RGBA and float32 (for DearPyGui)
        image_rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        image_rgba = np.concatenate([image_rgb, 255 * np.ones((*image_rgb.shape[:2], 1), dtype=np.uint8)], axis=2)
        image_rgba = image_rgba.astype(np.float32) / 255.0

        height, width, channels = image_rgba.shape;
        tag_texture = "preview_texture";
        drawlist_tag = "preview_drawlist";

        # Update slider ranges dynamically to match preview dimensions
        if dpg.does_item_exist("zoom_x1"):
            dpg.configure_item("zoom_x1", max_value=width)
            dpg.configure_item("zoom_x2", max_value=width)
        if dpg.does_item_exist("zoom_y1"):
            dpg.configure_item("zoom_y1", max_value=height)
            dpg.configure_item("zoom_y2", max_value=height)

        flat_rgba = image_rgba.flatten().tolist()
        log(f"[DEBUG] Preview shape = {image_rgba.shape}, width={width}, height={height}")
        # Remove old drawlist first (it references the texture)
        if dpg.does_item_exist(drawlist_tag):
            dpg.delete_item(drawlist_tag)

        # Now remove the old texture
        if dpg.does_item_exist(tag_texture):
            dpg.delete_item(tag_texture)

        # Recreate the texture with the new dimensions
        dpg.add_dynamic_texture(
            width,
            height,
            flat_rgba,
            tag=tag_texture,
            parent="texreg"
        )

        # Recreate the drawlist
        with dpg.drawlist(
                width=width,
                height=height,
                parent="preview_image_group",
                tag=drawlist_tag
        ):
            dpg.draw_image(tag_texture, (0, 0), (width, height))

            dpg.bind_item_handler_registry(drawlist_tag, "preview_handlers")

            # Square zoom box from X, Y, and Size
            zoom_x = int(dpg.get_value("zoom_x"))
            zoom_y = int(dpg.get_value("zoom_y"))
            zoom_size = int(dpg.get_value("zoom_size"))

            x1 = max(0, zoom_x)
            x2 = min(width, zoom_x + zoom_size)

            # Flip Y axis: (0,0) = bottom-left
            y1 = max(0, height - (zoom_y + zoom_size))
            y2 = min(height, height - zoom_y)

            if x2 - x1 < 2 or y2 - y1 < 2:
                log("[WARN] Zoom box too small, skipping update.")
                return

            dpg.draw_rectangle((x1, y1), (x2, y2), color=(255, 0, 0, 255), thickness=2)

            dpg.draw_rectangle((x1, y1), (x2, y2), color=(255, 0, 0, 255), thickness=2)

        # Ensure valid crop region from slider values
        scale_x = orig_w / width
        scale_y = orig_h / height
        crop_x1 = int(x1 * scale_x)
        crop_x2 = int(x2 * scale_x)

        # Flip Y for original frame too
        crop_y1 = int(y1 * scale_y)
        crop_y2 = int(y2 * scale_y)

        # Validate crop region strictly
        if crop_x2 <= crop_x1 or crop_y2 <= crop_y1:
            log(f"[WARN] Invalid crop box ({crop_x1},{crop_y1})→({crop_x2},{crop_y2}), skipping update.")
            return

        zoom_crop = frame[crop_y1:crop_y2, crop_x1:crop_x2].copy()

        # Double-check crop validity
        if zoom_crop is None or zoom_crop.size == 0:
            log("[WARN] Zoom crop region is empty after slicing.")
            return
        if zoom_crop.shape[0] < 2 or zoom_crop.shape[1] < 2:
            log(f"[WARN] Zoom crop too small ({zoom_crop.shape}), skipping update.")
            return

        # Safe resize of zoom crop
        zoom_preview_w = 300
        if zoom_crop is None or zoom_crop.size == 0:
            log("[WARN] Zoom crop is empty, skipping update.")
            return

        crop_h, crop_w = zoom_crop.shape[:2]
        if crop_w < 1 or crop_h < 1:
            log(f"[WARN] Invalid zoom crop size ({crop_w}x{crop_h}), skipping update.")
            return

        try:
            zoom_scale = zoom_preview_w / float(crop_w)
            new_h = int(max(1, round(crop_h * zoom_scale)))
            zoom_size = (int(zoom_preview_w), new_h)

            if zoom_size[0] < 2 or zoom_size[1] < 2:
                log(f"[WARN] Zoom resize too small {zoom_size}, skipping update.")
                return

            zoom_resized = cv2.resize(zoom_crop, zoom_size)

        except Exception as e:
            log(f"[ERROR] cv2.resize failed: {e}, crop=({crop_w}x{crop_h}), zoom_size={zoom_size if 'zoom_size' in locals() else 'N/A'}")
            return

        def safe_int(value, default=0):
            try:
                return int(value)
            except Exception:
                return default

        font_size = safe_int(dpg.get_value("font_size_input"), 20)
        thickness = safe_int(dpg.get_value("font_thickness_input"), 1)
        offset_x = safe_int(dpg.get_value("text_x_pos"), 0)
        offset_y = safe_int(dpg.get_value("text_y_pos"), 0)

        # === Overlay text ===
        try:
            suffix = dpg.get_value("txt_suffix") or ""  # get user suffix, fallback empty
            text_str = f"0 {suffix}"  # combine

            zoom_resized = draw_text_on_image(
                zoom_resized,
                text_str,
                bg_color=tuple(int(dpg.get_value(tag) or 0) for tag in ("color_r_input_1", "color_g_input_1", "color_b_input_1")),
                text_color = tuple(int(dpg.get_value(tag) or 0) for tag in ("color_r_input_2", "color_g_input_2", "color_b_input_2")),
                font_size=font_size,
                thickness=thickness,
                offset_x=offset_x,
                offset_y=offset_y
                )

        except Exception as e:
            log(f"[ERROR] draw_text_on_image failed: {e}")

        zoom_rgb = cv2.cvtColor(zoom_resized, cv2.COLOR_BGR2RGB)
        zoom_rgba = np.concatenate([zoom_rgb, 255 * np.ones((*zoom_rgb.shape[:2], 1), dtype=np.uint8)], axis=2);
        zoom_rgba = zoom_rgba.astype(np.float32) / 255.0
        zoom_height, zoom_width, _ = zoom_rgba.shape;
        zoom_tex_tag = "zoom_texture";
        zoom_img_tag = "zoom_image";
        flat_zoom = zoom_rgba.flatten().tolist()
        log(f"[DEBUG] Zoom shape = {zoom_rgba.shape}, width={zoom_width}, height={zoom_height}, size={zoom_size}")
        # Verify buffer length matches expected size
        expected_len = zoom_width * zoom_height * 4
        if len(flat_zoom) != expected_len:
            log(f"[ERROR] Zoom buffer length mismatch: got {len(flat_zoom)}, expected {expected_len}")
            return

        if dpg.does_item_exist(zoom_tex_tag):
            dpg.set_value(zoom_tex_tag, flat_zoom)
        else:
            dpg.add_dynamic_texture(zoom_width, zoom_height, flat_zoom, tag=zoom_tex_tag, parent="texreg")

        if dpg.does_item_exist(zoom_img_tag): dpg.delete_item(zoom_img_tag)
        dpg.add_image(zoom_tex_tag, tag=zoom_img_tag, parent="zoom_preview_group", width=zoom_size[0], height=zoom_size[1])

        log(f"[✓] Preview updated @ {start_time:.1f}s")

    except Exception as e:
        log(f"[ERROR] update_video_preview: {e}")

###### SLIDESHOW COMPILE HANDLING ######

def compile_slideshow():
    try:
        video_path = dpg.get_value("video_file_path")
        if not os.path.isfile(video_path):
            log("[ERROR] No valid video file selected.")
            return

        num_images = int(dpg.get_value("num_images"))
        time_increment = float(dpg.get_value("time_increment"))

        num_images = int(dpg.get_value("num_images"))
        time_increment = float(dpg.get_value("time_increment"))
        start_time = float(dpg.get_value("start_time_input"))
        img_duration = float(dpg.get_value("img_duration"))
        output_format = dpg.get_value("output_format")
        suffix = dpg.get_value("txt_suffix") or ""

        # Text & zoom params
        font_size = int(dpg.get_value("font_size_input"))
        thickness = int(dpg.get_value("font_thickness_input"))
        offset_x = int(dpg.get_value("text_x_pos"))
        offset_y = int(dpg.get_value("text_y_pos"))
        bg_color = tuple(int(dpg.get_value(tag) or 0) for tag in ("color_r_input_1", "color_g_input_1", "color_b_input_1"))
        text_color = tuple(int(dpg.get_value(tag) or 0) for tag in ("color_r_input_2", "color_g_input_2", "color_b_input_2"))
        zoom_x = int(dpg.get_value("zoom_x"))
        zoom_y = int(dpg.get_value("zoom_y"))
        zoom_size = int(dpg.get_value("zoom_size"))

        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        duration = total_frames / fps if fps > 0 else 0

        if start_time > duration:
            log(f"[ERROR] Start time {start_time}s beyond video length {duration:.1f}s")
            cap.release()
            return

        # Check runtime feasibility
        expected_end = start_time + (num_images - 1) * time_increment
        if expected_end > duration:
            log(f"[WARN] Requested slideshow runtime exceeds video length ({expected_end:.1f}s > {duration:.1f}s). Truncating.")
            max_images = int((duration - start_time) // time_increment) + 1
            num_images = max(1, max_images)

        # Prepare output dirs
        base_name = os.path.splitext(os.path.basename(video_path))[0]
        out_dir = os.path.join(OUTPUT_DIR, base_name)
        img_dir = os.path.join(out_dir, "Images")
        os.makedirs(img_dir, exist_ok=True)

        log(f"[INFO] Starting slideshow compile for '{base_name}'")
        log(f"[DEBUG] num_images={num_images}, time_increment={time_increment}s, start_time={start_time}s, duration={duration:.1f}s, format={output_format}")

        images = []
        for i in range(num_images):
            t = start_time + i * time_increment
            frame_num = int(t * fps)
            log(f"[DEBUG] Collecting image {i+1}/{num_images} at {t:.1f}s (frame {frame_num})")

            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
            ret, frame = cap.read()
            if not ret:
                log(f"[WARN] Could not read frame at {t:.1f}s, skipping")
                continue

            if preview_rotation == 90:
                frame = cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
            elif preview_rotation == 180:
                frame = cv2.rotate(frame, cv2.ROTATE_180)
            elif preview_rotation == 270:
                frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)

            # === Match preview crop logic ===
            orig_h, orig_w = frame.shape[:2]
            max_width, max_height = 720, 400
            scale_w = max_width / orig_w
            scale_h = max_height / orig_h
            scale = min(scale_w, scale_h, 1.0)
            preview_w, preview_h = int(orig_w * scale), int(orig_h * scale)

            # Preview coords
            x1 = max(0, zoom_x)
            x2 = min(preview_w, zoom_x + zoom_size)
            y1 = max(0, preview_h - (zoom_y + zoom_size))
            y2 = min(preview_h, preview_h - zoom_y)

            # Map back to original
            scale_x = orig_w / preview_w
            scale_y = orig_h / preview_h
            crop_x1 = int(x1 * scale_x)
            crop_x2 = int(x2 * scale_x)
            crop_y1 = int(y1 * scale_y)
            crop_y2 = int(y2 * scale_y)

            zoom_crop = frame[crop_y1:crop_y2, crop_x1:crop_x2].copy()
            if zoom_crop.size == 0:
                log(f"[WARN] Empty crop at {t:.1f}s, skipping")
                continue

            zoom_resized = cv2.resize(zoom_crop, (300, int(zoom_crop.shape[0] * 300 / zoom_crop.shape[1])))

            # Format time suffix
            elapsed = int(i * time_increment)
            if elapsed >= 60:
                mins, secs = divmod(elapsed, 60)
                if secs == 0:
                    text_str = f"{mins} min"
                else:
                    text_str = f"{mins} min {secs} {suffix}"
            else:
                text_str = f"{elapsed} {suffix}"

            # Overlay text
            zoom_resized = draw_text_on_image(
                zoom_resized, text_str, bg_color=bg_color, text_color=text_color,
                font_size=font_size, thickness=thickness, offset_x=offset_x, offset_y=offset_y
            )

            pil_img = Image.fromarray(cv2.cvtColor(zoom_resized, cv2.COLOR_BGR2RGB))
            images.append(pil_img)

            # Save frame in Images folder
            img_path = os.path.join(img_dir, f"frame_{i:03d}.png")
            pil_img.save(img_path)
            log(f"[DEBUG] Saved {img_path}")

        cap.release()
        if not images:
            log("[ERROR] No images were generated.")
            return

        out_path = os.path.join(out_dir, f"{base_name}.{output_format.lower()}")

        if output_format == "GIF":
            images[0].save(out_path, save_all=True, append_images=images[1:], duration=int(img_duration*1000), loop=0)
        elif output_format == "MP4":
            h, w = images[0].size[1], images[0].size[0]
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(out_path, fourcc, 1/img_duration, (w, h))
            for img in images:
                writer.write(cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR))
            writer.release()

        # Save settings alongside slideshow
        settings_out_path = os.path.join(out_dir, f"{base_name}.settings.txt")
        with open(settings_out_path, "w", encoding="utf-8") as f:
            for tag, (default, _, _) in SETTINGS_DEFAULTS.items():
                if dpg.does_item_exist(tag):
                    val = dpg.get_value(tag)
                    f.write(f"{tag}={val}\n")
        log(f"[✓] Settings saved to {settings_out_path}")

        log(f"[✓] Slideshow saved to {out_path}")
        log(f"[✓] {len(images)} images saved in {img_dir}")
        log(f"[INFO] Slideshow compile finished.")

    except Exception as e:
        log(f"[ERROR] compile_slideshow: {e}")

###### GUI HANDLING ######

def preview_clicked(sender, app_data):

    mouse_x, mouse_y = dpg.get_drawing_mouse_pos()
    log(f"[DEBUG] Click at ({mouse_x:.1f}, {mouse_y:.1f})")

    width = dpg.get_item_configuration("preview_drawlist")["width"]
    height = dpg.get_item_configuration("preview_drawlist")["height"]

    zoom_size = int(dpg.get_value("zoom_size"))

    new_x = int(mouse_x - zoom_size / 2)
    new_y = int((height - mouse_y) - zoom_size / 2)

    new_x = max(0, min(new_x, width - zoom_size))
    new_y = max(0, min(new_y, height - zoom_size))

    dpg.set_value("zoom_x", new_x)
    dpg.set_value("zoom_y", new_y)

    update_video_preview()

def rotate_preview_90():
    global preview_rotation

    preview_rotation = (preview_rotation + 90) % 360

    log(f"[INFO] Preview rotation set to {preview_rotation}°")

    update_video_preview()

def open_file_dialog(sender, app_data, user_data):
    global last_selected_path

    root = Tk()
    root.withdraw()

    if last_selected_path and os.path.isdir(last_selected_path):
        initial_dir = os.path.dirname(last_selected_path)
    else:
        initial_dir = os.path.expanduser("~")

    if last_selected_path and os.path.isfile(last_selected_path):
        initial_dir = os.path.dirname(last_selected_path)  # Go up one level
    else:
        initial_dir = os.path.expanduser("~")

    file_path = filedialog.askopenfilename(title="Select video file", initialdir=initial_dir, filetypes=[("Video Files", "*.mp4 *.avi *.mov")])

    root.destroy()

    if file_path:
        last_selected_path = file_path

        path_tag = user_data["path_tag"]
        video_tag = user_data["video_tag"]
        file_name = os.path.basename(file_path)

        if dpg.does_item_exist(path_tag):
            dpg.set_value(path_tag, file_path)
        if dpg.does_item_exist(video_tag):
            dpg.set_value(video_tag, file_name)

        update_video_preview()
        update_runtime_summary()

def open_settings_dialog(sender, app_data, user_data):
    root = Tk()
    root.withdraw()

    file_path = filedialog.askopenfilename(
        title="Select Settings File",
        initialdir=os.path.expanduser("~"),
        filetypes=[("Settings Files", "*.txt")]
    )

    root.destroy()

    if not file_path:
        return

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                if "=" not in line:
                    continue
                tag, val = line.strip().split("=", 1)
                if not dpg.does_item_exist(tag):
                    continue
                default, min_val, max_val = SETTINGS_DEFAULTS.get(tag, (None,None,None))

                # Cast properly
                if isinstance(default, bool):
                    value = (val.lower() in ("true", "1"))
                elif isinstance(default, float):
                    value = float(val)
                elif isinstance(default, int):
                    try:
                        value = int(val)
                    except ValueError:
                        value = int(float(val))
                else:
                    value = val

                if min_val is not None:
                    value = max(min_val, value)
                if max_val is not None:
                    value = min(max_val, value)

                dpg.set_value(tag, value)
        log(f"[✓] Settings loaded from {file_path}")
        update_video_preview()
        update_runtime_summary()
    except Exception as e:
        log(f"[ERROR] Failed to load settings from {file_path}: {e}")

def update_color_preview(sender, app_data, user_data):
    r_tag, g_tag, b_tag, preview_tag = user_data
    r = dpg.get_value(r_tag)
    g = dpg.get_value(g_tag)
    b = dpg.get_value(b_tag)

    theme_tag = f"{preview_tag}_theme_{dpg.generate_uuid()}"

    if dpg.does_item_exist(theme_tag):
        dpg.delete_item(theme_tag)

    with dpg.theme(tag=theme_tag):
        with dpg.theme_component(dpg.mvButton):
            color = (r, g, b, 255)
            dpg.add_theme_color(dpg.mvThemeCol_Button, color, category=dpg.mvThemeCat_Core)
            dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, color, category=dpg.mvThemeCat_Core)
            dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, color, category=dpg.mvThemeCat_Core)

    if dpg.does_item_exist(preview_tag):
        dpg.bind_item_theme(preview_tag, theme_tag)

def open_color_palette_callback(sender, app_data, user_data):
    r_tag, g_tag, b_tag, preview_tag = user_data
    popup_tag = f"{preview_tag}_popup"
    color_picker_tag = f"{preview_tag}_color_picker"
    preview_button_tag = f"{preview_tag}_picker_preview"

    if dpg.does_item_exist(popup_tag): dpg.delete_item(popup_tag)

    r = dpg.get_value(r_tag)
    g = dpg.get_value(g_tag)
    b = dpg.get_value(b_tag)

    def apply_color():
        color = dpg.get_value(color_picker_tag)
        r_new = round(color[0])
        g_new = round(color[1])
        b_new = round(color[2])
        dpg.set_value(r_tag, r_new)
        dpg.set_value(g_tag, g_new)
        dpg.set_value(b_tag, b_new)
        update_color_and_preview(None, None, (r_tag, g_tag, b_tag, preview_tag))
        dpg.delete_item(popup_tag)

    with dpg.window(label="Color Picker", modal=True, tag=popup_tag, width=350, height=400, no_move=True, no_resize=True, on_close=lambda: dpg.delete_item(popup_tag)):
        dpg.add_text("Select a color:")
        dpg.add_color_picker(default_value=[r / 255.0, g / 255.0, b / 255.0, 1.0],
                             tag=color_picker_tag,
                             width=260,
                             no_alpha=True,
                             display_rgb=True,
                             display_hsv=False,
                             display_hex=False,
                             no_side_preview=False,
                             no_small_preview=True)
        dpg.add_spacer(height=5)
        dpg.add_button(label="OK", callback=lambda: apply_color())

        # Live update preview swatch
        def live_update(sender, app_data, user_data):
            # app_data is floats [0-1]
            r_temp = round(app_data[0] * 255)
            g_temp = round(app_data[1] * 255)
            b_temp = round(app_data[2] * 255)

            # temporarily update the preview swatch only
            dpg.set_value(r_tag, r_temp)
            dpg.set_value(g_tag, g_temp)
            dpg.set_value(b_tag, b_temp)

            if dpg.does_item_exist(preview_button_tag):
                update_color_preview(None, None, (r_tag, g_tag, b_tag, preview_button_tag))

        dpg.set_item_callback(color_picker_tag, live_update)

def apply_color_from_picker(color, r_tag, g_tag, b_tag, preview_tag):
    r = int(color[0] * 255)
    g = int(color[1] * 255)
    b = int(color[2] * 255)

    dpg.set_value(r_tag, r)
    dpg.set_value(g_tag, g)
    dpg.set_value(b_tag, b)

    update_color_preview(None, None, (r_tag, g_tag, b_tag, preview_tag))

    # Close the popup
    popup_tag = f"{preview_tag}_popup"
    if dpg.does_item_exist(popup_tag):
        dpg.delete_item(popup_tag)

def format_mmss(seconds: float) -> str:
    mins, secs = divmod(int(seconds), 60)
    return f"{mins:02}:{secs:02}"

def update_runtime_summary():
    try:
        video_path = dpg.get_value("video_file_path")
        duration = 0
        if os.path.isfile(video_path):
            cap = cv2.VideoCapture(video_path)
            fps = cap.get(cv2.CAP_PROP_FPS)
            total_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
            duration = total_frames / fps if fps > 0 else 0
            cap.release()

        start_time = float(dpg.get_value("start_time_input"))
        num_images = int(dpg.get_value("num_images"))
        time_increment = float(dpg.get_value("time_increment"))
        img_duration = float(dpg.get_value("img_duration"))

        expected_end = start_time + (num_images - 1) * time_increment
        if expected_end > duration:
            expected_end = duration

        # --- Runtime summary boxes ---
        dpg.set_value("video_length_box", format_mmss(duration))
        dpg.set_value("run_start_box", format_mmss(start_time))
        dpg.set_value("run_end_box", format_mmss(expected_end))

        # --- Compile/collection length boxes ---
        compile_length = num_images * img_duration
        collection_length = (num_images - 1) * time_increment if num_images > 1 else 0

        dpg.set_value("compile_length", format_mmss(compile_length))
        dpg.set_value("collection_length", format_mmss(collection_length))

    except Exception as e:
        log(f"[ERROR] update_runtime_summary: {e}")

def setup_gui():
    dpg.create_context()
    #with dpg.handler_registry():
    #    dpg.add_mouse_click_handler(button=dpg.mvMouseButton_Left, callback=preview_clicked)

    with dpg.item_handler_registry(tag="preview_handlers"):
        dpg.add_item_clicked_handler(button=dpg.mvMouseButton_Left, callback=preview_clicked)

    with dpg.texture_registry(tag="texreg"): pass

    with dpg.window(label="Slideshow Compiler", width=800, height=950, no_collapse=True, no_close=True, no_move=True, no_resize=True, pos=(0, 0)):
        with dpg.tab_bar(tag="main_tab_bar"):
            with dpg.tab(label="Settings"):
                dpg.add_text("Video File Directory:")

                with dpg.table(tag="directory_table", header_row=True, width=770, height=40, scrollX=True, borders_innerH=True, borders_outerH=True, borders_innerV=True, borders_outerV=True, policy=mvTable_SizingStretchProp):
                    dpg.add_table_column(label="Video")
                    dpg.add_table_column(label="Path")
                    dpg.add_table_column(label="Set")

                    with dpg.table_row():
                        dpg.add_input_text(tag=video_tag, readonly=True, width=150)
                        dpg.add_input_text(tag=path_tag, readonly=True, width=500)
                        dpg.add_button(label="Set path", callback=open_file_dialog, user_data={"video_tag": video_tag, "path_tag": path_tag})

                dpg.add_text("Image Output Settings:")

                with dpg.group(horizontal=True):
                    with dpg.group():
                        dpg.add_input_int(label="Text y positioning", tag="text_y_pos", width=100, default_value=0, min_value=0, step=1, step_fast=10, callback=lambda s,a,u: clamp_and_update("text_y_pos", 0,300))
                        dpg.add_input_int(label="Text x positioning", tag="text_x_pos", width=100, default_value=0, min_value=0, step=1, step_fast=10, callback=lambda s,a,u: clamp_and_update("text_x_pos", -150,150))
                    dpg.add_spacer(width=50)
                    with dpg.group():
                        dpg.add_input_int(label="Font Size", tag="font_size_input", width=100, default_value=20, min_value=1, step=1, step_fast=10, callback=lambda s,a,u: clamp_and_update("font_size_input", 1,80))
                        dpg.add_input_int(label="Font Thickness", tag="font_thickness_input", width=100, default_value=0, min_value=0, step=1, step_fast=10, callback=lambda s,a,u: clamp_and_update("font_thickness_input", 0,5))
                    dpg.add_spacer(width=50)
                    with dpg.group():
                        dpg.add_button(label="Load Settings", tag="load_settings_file", width=100, callback=open_settings_dialog)

                with dpg.table(header_row=True, width=770, borders_innerH=True, borders_outerH=True, borders_innerV=True, borders_outerV=True, policy=mvTable_SizingStretchProp):
                    dpg.add_table_column(label="Label");
                    dpg.add_table_column(label="R");
                    dpg.add_table_column(label="G");
                    dpg.add_table_column(label="B");
                    dpg.add_table_column(label="Preview");
                    dpg.add_table_column(label="Colour Picker")
                    dpg.add_table_column(label="Draw")

                    with dpg.table_row():
                        dpg.add_text("Background Colour")
                        dpg.add_input_int(tag="color_r_input_1", width=60, default_value=255, min_value=0, max_value=255, step=0, step_fast=0, callback=update_color_and_preview, user_data=("color_r_input_1", "color_g_input_1", "color_b_input_1", "preview_1"))
                        dpg.add_input_int(tag="color_g_input_1", width=60, default_value=255, min_value=0, max_value=255, step=0, step_fast=0, callback=update_color_and_preview, user_data=("color_r_input_1", "color_g_input_1", "color_b_input_1", "preview_1"))
                        dpg.add_input_int(tag="color_b_input_1", width=60, default_value=255, min_value=0, max_value=255, step=0, step_fast=0, callback=update_color_and_preview, user_data=("color_r_input_1", "color_g_input_1", "color_b_input_1", "preview_1"))
                        dpg.add_button(label="", tag="preview_1", width=40, height=20)
                        dpg.add_button(label="Open Colour Palette", callback=open_color_palette_callback, user_data=("color_r_input_1", "color_g_input_1", "color_b_input_1", "preview_1"))
                        dpg.add_checkbox(label="", tag="draw_bg_checkbox", default_value=True, callback=lambda s,a,u: update_video_preview())
                    with dpg.table_row():
                        dpg.add_text("Text Colour")
                        dpg.add_input_int(tag="color_r_input_2", width=60, default_value=0, min_value=0, max_value=255, step=0, step_fast=0, callback=update_color_and_preview, user_data=("color_r_input_2", "color_g_input_2", "color_b_input_2", "preview_2"))
                        dpg.add_input_int(tag="color_g_input_2", width=60, default_value=0, min_value=0, max_value=255, step=0, step_fast=0, callback=update_color_and_preview, user_data=("color_r_input_2", "color_g_input_2", "color_b_input_2", "preview_2"))
                        dpg.add_input_int(tag="color_b_input_2", width=60, default_value=0, min_value=0, max_value=255, step=0, step_fast=0, callback=update_color_and_preview, user_data=("color_r_input_2", "color_g_input_2", "color_b_input_2", "preview_2"))
                        dpg.add_button(label="", tag="preview_2", width=40, height=20)
                        dpg.add_button(label="Open Colour Palette", callback=open_color_palette_callback, user_data=("color_r_input_2", "color_g_input_2", "color_b_input_2", "preview_2"))
                        dpg.add_checkbox(label="", tag="draw_text_checkbox", default_value=True, callback=lambda s,a,u: update_video_preview())

                dpg.add_separator()

                with dpg.group(horizontal=True):
                    with dpg.group():
                        dpg.add_text("Image Collection Settings:")
                        with dpg.group():
                            dpg.add_input_float(label="Number of Images", tag="num_images", width=100, format="%.0f", default_value=10, step=1, callback=lambda s, a, u: (clamp_value("num_images", min_val=1), update_runtime_summary()))
                            dpg.add_input_float(label="Image Time Increment (s)", tag="time_increment", width=100, format="%.0f", default_value=5, step=1, callback=lambda s, a, u: (clamp_value("time_increment", min_val=1), update_runtime_summary()))
                            dpg.add_input_float(label="Still Collection Start Time (s)", tag="start_time_input", width=100, min_value=0, format="%.1f", default_value=0.0, step=0.1, callback=lambda s, a, u: (clamp_and_update("start_time_input", min_val=0), update_runtime_summary()))

                    dpg.add_spacer(width=1)

                    with dpg.group():
                        dpg.add_text("Compiling Settings:")
                        with dpg.group():
                            dpg.add_input_float(label="Image Duration (s)", tag="img_duration", width=100, format="%.1f", default_value=0.5, min_value=0.1, max_value=5, step=0.1, callback=lambda s, a, u: (clamp_value("img_duration", min_val=0.1, max_val=5), update_runtime_summary()))
                            dpg.add_combo(label="Format", tag="output_format", width=100, items=["GIF", "MP4"], default_value="GIF") # Needs adding to save_settings, and is used in compiling
                            dpg.add_input_text(label="Seconds Suffix", tag="txt_suffix", width=100, default_value="s", callback=lambda s,a,u: update_video_preview()) # Needs adding to save_settings, and is used in compiling

                    dpg.add_spacer(width=1)

                    with dpg.group():
                        dpg.add_text("Compile Runtime Summary:")
                        with dpg.group():
                            dpg.add_input_text(label="Run Start", tag="run_start_box", width=60, readonly=True, default_value="00:00")
                            dpg.add_input_text(label="Run End", tag="run_end_box", width=60, readonly=True, default_value="00:00")
                            dpg.add_input_text(label="Video Length", tag="video_length_box", width=60, readonly=True, default_value="00:00")

                dpg.add_separator()

                with dpg.group(horizontal=True):
                    with dpg.group():
                        with dpg.group(horizontal=True):
                            dpg.add_text("Preview:")
                            dpg.add_button(label="Rotate 90°", callback=lambda: rotate_preview_90())

                        dpg.add_spacer(height=4)

                        dpg.add_group(tag="preview_image_group")
                        dpg.add_text("Zoom Box Controls (Square):")
                        with dpg.group():
                            dpg.add_input_int(label="X Position", tag="zoom_x", width=100, min_value=0, default_value=0, step=1, step_fast=10, callback=lambda s, a, u: clamp_and_update("zoom_x", min_val=0))
                            dpg.add_input_int(label="Y Position", tag="zoom_y", width=100, min_value=0, default_value=0, step=1, step_fast=10, callback=lambda s, a, u: clamp_and_update("zoom_y", min_val=0))
                            dpg.add_input_int(label="Zoom Size", tag="zoom_size", width=100, min_value=1, default_value=100, step=1, step_fast=10, callback=lambda s, a, u: clamp_and_update("zoom_size", min_val=0))

                    with dpg.group():
                        dpg.add_text("Zoomed Region:")
                        dpg.add_spacer(height=4)
                        dpg.add_group(tag="zoom_preview_group")


                dpg.add_separator()

                with dpg.group():
                    with dpg.group(horizontal=True):
                        dpg.add_button(label="Save Settings", callback=lambda s, a, u: save_settings())
                        dpg.add_button(label="Compile Slideshow", callback=lambda s,a,u: compile_slideshow())
                        dpg.add_button(label="Reset Settings", callback=lambda s, a, u: reset_settings())
                        with dpg.group(horizontal=True):
                            dpg.add_text("Compile Length:")
                            dpg.add_input_text(tag="compile_length", width=60, readonly=True, default_value="00:00")
                        with dpg.group(horizontal=True):
                            dpg.add_text("Collection Length:")
                            dpg.add_input_text(tag="collection_length", width=60, readonly=True, default_value="00:00")

            with dpg.tab(label="Logging", tag="logging_tab"):
                dpg.add_child_window(tag="log_window", width=770, height=400, border=True)
                with dpg.group(horizontal=True):
                    dpg.add_button(label="Clear Logs", callback=lambda s, a, u: dpg.delete_item("log_window", children_only=True))
                    dpg.add_button(label="Save Log", callback=lambda s, a, u: save_log_to_file())

    dpg.create_viewport(title='Slideshow Compiler', width=800, height=950)
    dpg.setup_dearpygui()

    # Initialize preview button colors
    update_color_preview(None, None, ("color_r_input_1", "color_g_input_1", "color_b_input_1", "preview_1"))
    update_color_preview(None, None, ("color_r_input_2", "color_g_input_2", "color_b_input_2", "preview_2"))

    dpg.show_viewport()
    dpg.set_frame_callback(1, lambda: log("[✓] Logging initialized."))
    dpg.set_frame_callback(2, lambda: load_settings())
    dpg.start_dearpygui()
    dpg.destroy_context()

###### SCRIPT RUN HANDLING ######

setup_gui()
