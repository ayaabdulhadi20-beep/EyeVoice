import os
import time
import urllib.parse
import threading
import winsound
import numpy as np
import cv2
import mediapipe as mp
from PIL import Image, ImageTk
import pyttsx3
import requests
import tkinter as tk

from config import (
    asset_path, load_config, app_config,
    TELEGRAM_BOT_TOKEN, GREEN_API_INSTANCE, GREEN_API_TOKEN, GREEN_API_URL,
    CONTACTS, PATIENTS_LIST
)
from tkinter import ttk, messagebox
from datetime import datetime
import json

# =========================================================================
# 0. تحميل الإعدادات ومحرك الذكاء الاصطناعي
# =========================================================================

from ai_service import ai_engine, get_predictions
smart_reply_context = None  # {'platform': ..., 'sender': ..., 'replies': [...]}


# =========================================================================
# 1. إعداد ملف التسجيل
# =========================================================================
from logger import write_log, write_log_separator
write_log_separator()
write_log("بدء تشغيل البرنامج")
write_log_separator()
# =========================================================================
# 2. Main Window and Background Setup
# =========================================================================
root = tk.Tk()
lang_var = tk.StringVar(value="العربية")
root.title("EyeVoice")

SCREEN_W = root.winfo_screenwidth()
SCREEN_H = root.winfo_screenheight()

BASE_W = 1280
BASE_H = 680

SCALE = min(SCREEN_W / BASE_W, SCREEN_H / BASE_H) * 0.95
SCALE = max(0.4, min(1.5, SCALE))

def s(val):
    """دالة لتحويل القيم الثابتة إلى قيم متكيفة مع الشاشة"""
    return max(1, int(val * SCALE))

def sf(val):
    """دالة لتحويل أحجام الخطوط"""
    return max(6, int(val * SCALE))

APP_W = s(BASE_W)
APP_H = s(BASE_H)

offset_x = (SCREEN_W - APP_W) // 2
offset_y = (SCREEN_H - APP_H) // 2

root.geometry(f"{APP_W}x{APP_H}+{offset_x}+{offset_y}")
root.minsize(s(800), s(500))
root.resizable(True, True)

MAIN_BG_COLOR = "#0D0604"
bg_win = None

try:
    if os.path.exists(asset_path("main_bg.png")):
        MAIN_BG_COLOR = "#000001"
        root.wm_attributes("-transparentcolor", MAIN_BG_COLOR)
        
        bg_win = tk.Toplevel(root)
        bg_win.overrideredirect(True)
        bg_win.geometry(f"{APP_W}x{APP_H}+{offset_x}+{offset_y}")
        bg_win.attributes("-topmost", False)
        
        main_bg_img = Image.open(asset_path("main_bg.png")).convert("RGBA")
        
        from PIL import ImageEnhance
        enhancer = ImageEnhance.Brightness(main_bg_img)
        main_bg_img = enhancer.enhance(0.4)

        main_bg_img = main_bg_img.resize((1920, 1080), Image.LANCZOS)
        global main_bg_tk
        main_bg_tk = ImageTk.PhotoImage(main_bg_img)
        lbl_main_bg = tk.Label(bg_win, image=main_bg_tk, bg="black")
        lbl_main_bg.pack(fill="both", expand=True)
        
        def sync_windows(event=None):
            if root.winfo_viewable():
                bg_win.geometry(f"{root.winfo_width()}x{root.winfo_height()}+{root.winfo_x()}+{root.winfo_y()}")
                bg_win.lower(root)
                
        root.bind("<Configure>", sync_windows)

        def put_behind(event=None):
            try:
                if bg_win.winfo_exists() and root.winfo_exists():
                    bg_win.lower(root)
                    root.lift()
                    root.focus_force()
            except:
                pass

        bg_win.bind("<Button>", put_behind)
        bg_win.bind("<ButtonRelease>", put_behind)
        bg_win.bind("<FocusIn>", put_behind)
        bg_win.bind("<Activate>", put_behind)
        
        lbl_main_bg.bind("<Button>", put_behind)
        lbl_main_bg.bind("<ButtonRelease>", put_behind)
        
        def sync_lower(event=None):
            try:
                if bg_win.winfo_exists() and root.winfo_exists():
                    bg_win.lower(root)
            except:
                pass
        root.bind("<FocusIn>", sync_lower)
except Exception as e:
    MAIN_BG_COLOR = "#0D0604"

root.configure(bg=MAIN_BG_COLOR)

header_frame = tk.Frame(root, bg=MAIN_BG_COLOR, pady=10)
header_frame.pack(side=tk.TOP, fill=tk.X)
lbl_title = tk.Label(header_frame, text="EyeVoice", font=("Segoe UI", sf(36), "bold"), bg=MAIN_BG_COLOR, fg="#C5A059")
lbl_title.pack(side=tk.TOP, anchor="center")

try:
    if os.path.exists(asset_path("settings_icon.png")):
        settings_img = Image.open(asset_path("settings_icon.png")).convert("RGBA")
        settings_img = settings_img.resize((s(40), s(40)), Image.LANCZOS)
        global settings_tk
        settings_tk = ImageTk.PhotoImage(settings_img)
        btn_settings = tk.Label(header_frame, image=settings_tk, bg=MAIN_BG_COLOR, cursor="hand2")
    else:
        btn_settings = tk.Label(header_frame, text="⚙️", font=("Segoe UI", sf(24)), bg=MAIN_BG_COLOR, fg="#DFCEC4", cursor="hand2")
except:
    btn_settings = tk.Label(header_frame, text="⚙️", font=("Segoe UI", sf(24)), bg=MAIN_BG_COLOR, fg="#DFCEC4", cursor="hand2")

btn_settings.place(relx=0.98, rely=0.5, anchor="e")

def toggle_lang_btn(event=None):
    global current_lang
    current_lang = "en" if current_lang == "ar" else "ar"
    try:
        lang_var.set("العربية" if current_lang == "ar" else "English")
    except: pass
    update_ui_language()
    text_var.set("")
    rebuild_keyboard()
    refresh_prediction_labels()
    play_click()

btn_settings.bind("<Button-1>", toggle_lang_btn)

try:
    icon_img = Image.open(asset_path("EyeVoice.jpeg"))
    icon_img = icon_img.resize((64, 64), Image.LANCZOS)
    icon_photo = ImageTk.PhotoImage(icon_img)
    root.iconphoto(True, icon_photo)
except Exception as e:
    pass

root.lift()
root.focus_force()
root.attributes('-topmost', True)
root.after(200, lambda: root.attributes('-topmost', False))

notification_window = None
notification_job = None

logo_watermark_img = None
try:
    logo_watermark_src = Image.open(asset_path("image_3b1a83.png"))
    logo_watermark_src = logo_watermark_src.convert("RGBA")
    datas = logo_watermark_src.getdata()
    newData = []
    for item in datas:
        newData.append((item[0], item[1], item[2], int(item[3] * 0.15)))
    logo_watermark_src.putdata(newData)
    logo_watermark_img = ImageTk.PhotoImage(logo_watermark_src.resize((s(150), s(40)), Image.LANCZOS))
except Exception as e:
    pass

def show_independent_notification(message, duration=4000, bg_color="#5C3A21"): 
    global notification_window, notification_job
    try:
        if notification_window is not None and notification_window.winfo_exists():
            notification_window.destroy()
    except:
        pass
    
    notification_window = tk.Toplevel(root)
    notification_window.overrideredirect(True)
    notification_window.configure(bg=bg_color)
    
    root.update_idletasks()
    root_x = root.winfo_x()
    root_y = root.winfo_y()
    root_width = root.winfo_width()
    
    notif_width = s(500)
    notif_height = s(100)
    x_pos = root_x + (root_width // 2) - (notif_width // 2)
    y_pos = root_y + s(20)
    
    notification_window.geometry(f"{notif_width}x{notif_height}+{x_pos}+{y_pos}")
    
    frame = tk.Frame(notification_window, bg=bg_color)
    frame.pack(fill=tk.BOTH, expand=True, padx=s(10), pady=s(10))
    
    icon_label = tk.Label(frame, text="📨", font=("Segoe UI", sf(24)), bg=bg_color, fg="#F5EBE6")
    icon_label.pack(side=tk.LEFT, padx=s(10))
    
    text_frame = tk.Frame(frame, bg=bg_color)
    text_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    
    msg_label = tk.Label(text_frame, text=message, font=("Segoe UI", sf(12), "bold"), 
                          bg=bg_color, fg="#F5EBE6", wraplength=s(400), justify=tk.RIGHT)
    msg_label.pack(pady=s(5))
    
    progress_bar = ttk.Progressbar(notification_window, length=notif_width - s(20), mode='determinate')
    progress_bar.pack(side=tk.BOTTOM, pady=s(5))
    
    def update_progress(step=0, total=100):
        try:
            if notification_window and notification_window.winfo_exists():
                progress_bar['value'] = step
                if step < total:
                    root.after(int(duration / total), update_progress, step + 1, total)
                else:
                    if notification_window and notification_window.winfo_exists():
                        notification_window.destroy()
        except:
            pass
    
    update_progress(0, 100)
    return notification_window

def show_rich_notification(platform, person_name, message_text, success=True):
    bg_color = "#1E4620" if success else "#721C24" 
    icon = "✅" if success else "❌"
    title = "تم الإرسال بنجاح" if success else "فشل الإرسال"
    
    platform_info = {
        "whatsapp": {"name": "واتساب", "icon": "💬"},
        "telegram": {"name": "تليجرام", "icon": "✈️"}
    }.get(platform, {"name": platform, "icon": "📱"})
    
    notification_text = f"""{icon} {title}
━━━━━━━━━━━━━━━━━━━
{platform_info['icon']} عبر {platform_info['name']} → {person_name}
📝 النص: {message_text[:60]}{'...' if len(message_text) > 60 else ''}
⏰ الوقت: {time.strftime('%I:%M %p')}"""
    
    notif_win = tk.Toplevel(root)
    notif_win.overrideredirect(True)
    notif_win.configure(bg=bg_color)
    
    root_x = root.winfo_x()
    root_y = root.winfo_y()
    root_width = root.winfo_width()
    
    notif_width = s(480)
    notif_height = s(160)
    x_pos = root_x + (root_width // 2) - (notif_width // 2)
    y_pos = root_y + s(30)
    
    notif_win.geometry(f"{notif_width}x{notif_height}+{x_pos}+{y_pos}")
    
    inner_frame = tk.Frame(notif_win, bg=bg_color)
    inner_frame.pack(fill=tk.BOTH, expand=True, padx=s(15), pady=s(10))
    
    title_label = tk.Label(inner_frame, text=notification_text, font=("Segoe UI", sf(11), "bold"),
                           bg=bg_color, fg="#F5EBE6", justify=tk.RIGHT, wraplength=s(430))
    title_label.pack(pady=s(5))
    
    progress = ttk.Progressbar(notif_win, length=notif_width - s(30), mode='determinate')
    progress.pack(side=tk.BOTTOM, pady=s(8))
    
    def animate_progress(step=0, steps=60):
        try:
            if notif_win and notif_win.winfo_exists():
                progress['value'] = (step / steps) * 100
                if step < steps:
                    root.after(100, animate_progress, step + 1, steps)
                else:
                    if notif_win and notif_win.winfo_exists():
                        notif_win.destroy()
        except:
            pass
    
    animate_progress(0, 60)
    return notif_win

# =========================================================================
# 3. الثوابت والإعدادات
# =========================================================================

selected_patient = None

# =========================================================================
# 4. المحرك الصوتي
from audio import VoiceEngine, voice_sys, play_click, play_back_sound, play_delete_sound, play_undo_sound, play_emergency_sound, play_emergency_warning, play_loud_back, play_single_back

# =========================================================================
# 5. التكملة التلقائية
# =========================================================================
# =========================================================================
# 6. واجهة المستخدم الرئيسية
# =========================================================================
frame_left = tk.Frame(root, bg=MAIN_BG_COLOR, padx=15, pady=10)
frame_left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

frame_right = tk.Frame(root, bg=MAIN_BG_COLOR, padx=5, pady=5)
frame_right.pack(side=tk.RIGHT, fill=tk.BOTH)

patient_frame = tk.Frame(frame_right, bg=MAIN_BG_COLOR)
patient_frame.pack(side=tk.TOP, fill=tk.X, pady=(s(5), s(5)))

lbl_patient_title = tk.Label(patient_frame, text="اختار المريض: 👥", font=("Segoe UI", sf(12), "bold"), 
         bg=MAIN_BG_COLOR, fg="#DFCEC4")
lbl_patient_title.pack(side=tk.TOP, anchor="e", padx=s(10), pady=(0, s(5)))

patient_names = [f"{p['name']} - غرفة {p['room']}" for p in PATIENTS_LIST]
selected_patient_var = tk.StringVar(value=patient_names[0])

try:
    if os.path.exists(asset_path("manage_btn.png")):
        p_img = Image.open(asset_path("manage_btn.png")).convert("RGBA")
        p_img = p_img.resize((s(330), s(60)), Image.LANCZOS)
        pat_bg_img = ImageTk.PhotoImage(p_img)
    else:
        pat_bg_img = ImageTk.PhotoImage(Image.open(asset_path("patient_dropdown_bg.png")))
        
    combo_canvas = tk.Canvas(patient_frame, width=s(330), height=s(60), bg=MAIN_BG_COLOR, bd=0, highlightthickness=0, cursor="hand2")
    combo_canvas.image = pat_bg_img
    combo_canvas.create_image(s(165), s(30), image=pat_bg_img)
    
    text_id = combo_canvas.create_text(s(25), s(30), text=selected_patient_var.get(), font=("Segoe UI", sf(13), "bold"), fill="#3D251E", anchor="w")
    combo_canvas.create_polygon(s(295), s(25), s(310), s(25), s(302), s(35), fill="#3D251E")
        
    dropdown_menu = tk.Menu(root, tearoff=0, bg="#DFCEC4", fg="#3D251E", font=("Segoe UI", sf(12), "bold"), activebackground="#8B5A2B", activeforeground="#FFFFFF")
    
    def update_canvas_and_trigger(name):
        selected_patient_var.set(name)
        combo_canvas.itemconfig(text_id, text=name)
        on_patient_select()
        
    for p_name in patient_names:
        dropdown_menu.add_command(label=p_name, command=lambda n=p_name: update_canvas_and_trigger(n))
        
    def show_dropdown(event):
        dropdown_menu.post(event.x_root, event.y_root)
        
    combo_canvas.bind("<Button-1>", show_dropdown)
    combo_canvas.pack(side=tk.TOP, anchor="w", padx=s(10))
    
    class DummyDropdown:
        def bind(self, *args): pass
    patient_dropdown = DummyDropdown()

    manage_canvas = tk.Canvas(patient_frame, width=s(330), height=s(60), bg=MAIN_BG_COLOR, bd=0, highlightthickness=0, cursor="hand2")
    
    global manage_bg_tk
    manage_bg_tk = None
    if os.path.exists(asset_path("manage_btn.png")):
        m_img = Image.open(asset_path("manage_btn.png")).convert("RGBA")
        m_img = m_img.resize((s(330), s(60)), Image.LANCZOS)
        manage_bg_tk = ImageTk.PhotoImage(m_img)
        manage_canvas.create_image(s(165), s(30), image=manage_bg_tk)
    else:
        manage_canvas.create_image(s(165), s(30), image=pat_bg_img)

    manage_text_id = manage_canvas.create_text(s(165), s(30), text="إدارة جهات الاتصال 📝", font=("Segoe UI", sf(13), "bold"), fill="#3D251E", anchor="center")
    manage_canvas.bind("<Button-1>", lambda e: open_contacts_manager())
    manage_canvas.pack(side=tk.TOP, anchor="w", padx=s(10), pady=(s(10), 0))

except Exception as e:
    patient_dropdown = ttk.Combobox(patient_frame, textvariable=selected_patient_var, 
                                    values=patient_names, font=("Segoe UI", sf(12), "bold"), 
                                    width=28, state="readonly")
    patient_dropdown.pack(side=tk.TOP, anchor="w", padx=s(10))

def on_patient_select(event=None):
    global selected_patient
    selected_text = selected_patient_var.get()
    for p in PATIENTS_LIST:
        if f"{p['name']} - غرفة {p['room']}" == selected_text:
            selected_patient = p
            try:
                lbl_notif_sub.config(text=f"المريض: {p['name']} | غرفة: {p['room']}")
            except NameError:
                pass
            break

patient_dropdown.bind("<<ComboboxSelected>>", on_patient_select)
on_patient_select()

video_container = tk.Frame(frame_right, bg="#C5A059", padx=4, pady=4)
video_container.pack(side=tk.TOP, pady=(s(5), s(10)))

video_inner = tk.Frame(video_container, bg="#3D251E", padx=2, pady=2)
video_inner.pack()

video_label = tk.Label(video_inner, bg=MAIN_BG_COLOR)
video_label.pack()

lbl_indep_notif = tk.Label(frame_right, text="Independent Notification", font=("Segoe UI", sf(12), "bold"), bg=MAIN_BG_COLOR, fg="#F5EBE6")
lbl_indep_notif.pack(side=tk.BOTTOM, pady=(0, s(5)))

notif_panel = tk.Frame(frame_right, bg="#A9A9A9", padx=2, pady=2)
notif_panel.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=(0, s(10)))

notif_inner = tk.Frame(notif_panel, bg="#EADBC8")
notif_inner.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)

lbl_notif_title = tk.Label(notif_inner, text="Emergency Message", font=("Segoe UI", sf(13), "bold"), bg="#EADBC8", fg="#8B0000")
lbl_notif_title.pack(pady=(s(5), 0))

lbl_notif_sub = tk.Label(notif_inner, text="Patient: Names, Room", font=("Segoe UI", sf(11)), bg="#EADBC8", fg="#3D251E")
lbl_notif_sub.pack()
on_patient_select()

lbl_notif_count = tk.Label(notif_inner, text="النظام جاهز", font=("Segoe UI", sf(11), "bold"), bg="#EADBC8", fg="#8B0000")
lbl_notif_count.pack()

notif_progress_canvas = tk.Canvas(notif_inner, width=s(250), height=s(12), bg="#D3C1B0", bd=0, highlightthickness=1, highlightbackground="#8B5A2B")
notif_progress_canvas.pack(pady=s(10))
notif_rect = notif_progress_canvas.create_rectangle(0, 0, 0, s(12), fill="#8B0000", outline="")

text_var = tk.StringVar(value="")

text_outer_shadow = tk.Frame(frame_left, bg="#261510", bd=0)
text_outer_shadow.pack(pady=10)

text_glow_border = tk.Frame(text_outer_shadow, bg="#8B5A2B", padx=2, pady=2)
text_glow_border.pack()

text_canvas_w = s(900)
text_canvas_h = s(170)

text_canvas = tk.Canvas(
    text_glow_border,
    width=text_canvas_w,
    height=text_canvas_h,
    bg="#DFCEC4",
    bd=0,
    highlightthickness=0
)
text_canvas.pack()

bg_photo_img = None
try:
    if os.path.exists(asset_path("Gemini_Generated_Image_jjut39jjut39jjut.png")):
        img_src = Image.open(asset_path("Gemini_Generated_Image_jjut39jjut39jjut.png"))
        img_src = img_src.resize((text_canvas_w, text_canvas_h), Image.LANCZOS)
        bg_photo_img = ImageTk.PhotoImage(img_src)
        text_canvas.create_image(text_canvas_w // 2, text_canvas_h // 2, image=bg_photo_img, anchor="center")
except Exception as e:
    pass

text_item_id = text_canvas.create_text(
    s(25), text_canvas_h // 2,
    text="",
    font=("Segoe UI", sf(24), "bold"),
    fill="#3D251E",
    anchor="w"
)

def update_canvas_text(*args):
    current_val = text_var.get()
    text_canvas.itemconfig(text_item_id, text=current_val)

text_var.trace_add("write", update_canvas_text)

class CanvasLabelAdapter:
    def config(self, **kwargs): pass
    def configure(self, **kwargs): pass
text_display = CanvasLabelAdapter()

prediction_outer_shadow = tk.Frame(frame_left, bg="#261510", bd=0)
prediction_outer_shadow.pack(pady=5)

prediction_glow_border = tk.Frame(prediction_outer_shadow, bg="#8B5A2B", padx=2, pady=2)
prediction_glow_border.pack()

pred_canvas_w = s(900)
pred_canvas_h = s(45)

prediction_canvas = tk.Canvas(
    prediction_glow_border,
    width=pred_canvas_w,
    height=pred_canvas_h,
    bg="#DFCEC4",
    bd=0,
    highlightthickness=0
)
prediction_canvas.pack()

bg_pred_photo_img = None
try:
    if os.path.exists(asset_path("Gemini_Generated_Image_4pviyg4pviyg4pvi.png")):
        img_pred_src = Image.open(asset_path("Gemini_Generated_Image_4pviyg4pviyg4pvi.png"))
        img_pred_src = img_pred_src.resize((pred_canvas_w, pred_canvas_h), Image.LANCZOS)
        bg_pred_photo_img = ImageTk.PhotoImage(img_pred_src)
        prediction_canvas.create_image(pred_canvas_w // 2, pred_canvas_h // 2, image=bg_pred_photo_img, anchor="center")
except Exception as e:
    pass

class PredictionButtonAdapter:
    def __init__(self, canvas, x, y, width, height, default_fg):
        self.canvas = canvas
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.default_fg = default_fg
        
        self.rect_id = self.canvas.create_rectangle(
            x - width//2, y - height//2, x + width//2, y + height//2,
            outline="", width=3
        )
        
        self.text_id = self.canvas.create_text(
            x, y, text="...", font=("Segoe UI", sf(13), "bold"), fill=self.default_fg, justify="center"
        )
        self.current_text = "..."

    def cget(self, attribute):
        if attribute == "text":
            return self.current_text
        return ""

    def config(self, **kwargs):
        if 'text' in kwargs:
            self.current_text = kwargs['text']
            self.canvas.itemconfig(self.text_id, text=self.current_text)
        if 'bg' in kwargs:
            if kwargs['bg'] == "#C5A059":
                self.canvas.itemconfig(self.rect_id, outline="#FFD700")
            else:
                self.canvas.itemconfig(self.rect_id, outline="")
                
    def configure(self, **kwargs):
        self.config(**kwargs)

prediction_buttons = []

button_configs = [
    {"x": pred_canvas_w * 0.18, "fg": "#3D251E"},
    {"x": pred_canvas_w * 0.50, "fg": "#DFCEC4"},
    {"x": pred_canvas_w * 0.82, "fg": "#3D251E"}
]

for config in button_configs:
    btn = PredictionButtonAdapter(
        prediction_canvas, 
        x=int(config["x"]), 
        y=int(pred_canvas_h * 0.50), 
        width=int(pred_canvas_w * 0.28), 
        height=int(pred_canvas_h * 0.80), 
        default_fg=config["fg"]
    )
    prediction_buttons.append(btn)

keyboard_frame = tk.Frame(frame_left, bg=MAIN_BG_COLOR)
keyboard_frame.pack(pady=10)

keys_arabic = [
    "ض", "ص", "ث", "ق", "ف", "غ", "ع", "ه", "خ", "ح", "ج", "د",
    "ش", "س", "ي", "ب", "ل", "ا", "ت", "ن", "م", "ك", "ط", "ذ",
    "ئ", "ء", "ؤ", "ر", "لا", "ى", "ة", "و", "ز", "ظ", "إلى", "في"
]

keys_english = [
    "Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P", "[", "]",
    "A", "S", "D", "F", "G", "H", "J", "K", "L", ";", "'", "\\",
    "Z", "X", "C", "V", "B", "N", "M", ",", ".", "/", "?", "!"
]

control_keys_ar = ["مسافة", "English 🌐", "مرحباً", "أنا بخير", "نعم", "أحتاج مساعدة", "صوت 🔊", "مسح", "واتساب 💬", "تيلجرام ✈️", "تنبيه عاجل 🚨"]
control_keys_en = ["Space", "عربي 🌐", "Hello", "I am fine", "Yes", "Help Me", "Speak 🔊", "Clear", "WhatsApp 💬", "Telegram ✈️", "Emergency 🚨"]

current_lang = "ar"
keyboard_mode = "letters" 
pending_platform = ""     

button_objects = [] 
all_keys_mapped = []
history_stack = []

def save_to_history():
    global history_stack
    history_stack.append(text_var.get())
    if len(history_stack) > 20:
        history_stack.pop(0)

def trigger_undo():
    global history_stack
    if history_stack:
        previous_text = history_stack.pop()
        text_var.set(previous_text)
        refresh_prediction_labels()
        play_undo_sound()

def rebuild_keyboard():
    global button_objects, all_keys_mapped
    
    if current_lang == "ar":
        lbl_indep_notif.config(text="إشعار مستقل")
        lbl_notif_title.config(text="مستشعر الطوارئ")
    else:
        lbl_indep_notif.config(text="Emergency Panel")
        lbl_notif_title.config(text="Nurse Call")
        
    for widget in keyboard_frame.winfo_children(): widget.destroy()
    button_objects.clear()
    all_keys_mapped.clear()
    
    if keyboard_mode == "select_contact":
        lbl_info = tk.Label(keyboard_frame, text=f" اختر مستلم رسالة الـ {pending_platform.upper()} بعينك: ", font=("Segoe UI", sf(13), "bold"), bg="#8B5A2B", fg="#FFFFFF", pady=s(5))
        lbl_info.grid(row=0, column=0, columnspan=6, pady=s(10), sticky="ew")
        
        for i, name in enumerate(CONTACTS.keys()):
            row = (i // 3) + 1
            col = (i % 3) * 2
            btn = tk.Label(keyboard_frame, text=name, font=("Segoe UI", sf(12), "bold"), bg="#EADBC8", fg="#3D251E",
                           relief=tk.RAISED, bd=3, width=15, height=2, anchor="center")
            btn.grid(row=row, column=col, columnspan=2, padx=s(8), pady=s(8))
            button_objects.append(btn)
            all_keys_mapped.append(("contact_name", name))
            
        cancel_text = "تراجع وإلغاء ❌" if current_lang == "ar" else "Cancel ❌"
        btn_cancel = tk.Label(keyboard_frame, text=cancel_text, font=("Segoe UI", sf(12), "bold"), bg="#5C3A21", fg="#FFFFFF",
                               relief=tk.RAISED, bd=3, width=12, height=2, anchor="center")
        btn_cancel.grid(row=4, column=2, columnspan=2, pady=s(12))
        button_objects.append(btn_cancel)
        all_keys_mapped.append(("cancel_contact", cancel_text))
        return

    kb_canvas_w = s(680)
    kb_canvas_h = s(285)
    social_panel = tk.Frame(keyboard_frame, bg=MAIN_BG_COLOR)
    social_panel.pack(side=tk.RIGHT, padx=(15, 0), pady=0, fill=tk.Y)
    
    social_title_text = "وسائل التواصل الاجتماعي" if current_lang == "ar" else "Social Media"
    lbl_social_title = tk.Label(social_panel, text=social_title_text, font=("Segoe UI", sf(11), "bold"), bg=MAIN_BG_COLOR, fg="#F5EBE6")
    lbl_social_title.pack(anchor="center", pady=(0, s(5)))
    
    social_btns_frame = tk.Frame(social_panel, bg=MAIN_BG_COLOR)
    social_btns_frame.pack(pady=(0, 15))
    
    social_canvas = tk.Canvas(social_btns_frame, width=s(200), height=s(90), bg=MAIN_BG_COLOR, bd=0, highlightthickness=0)
    social_canvas.pack()
    
    sliders_canvas = tk.Canvas(social_panel, width=s(200), height=s(140), bg=MAIN_BG_COLOR, bd=0, highlightthickness=0)
    sliders_canvas.pack(fill=tk.BOTH, expand=True, padx=0, pady=0)
    
    global speed_box_tk, knob_tk, global_speed_val, global_ear_val, speed_knob, ear_knob
    speed_box_tk = None
    knob_tk = None
    try:
        from PIL import Image, ImageTk
        if os.path.exists(asset_path("speed_box.jpg")):
            s_img = Image.open(asset_path("speed_box.jpg")).convert("RGBA")
            s_img = s_img.resize((s(200), s(140)), Image.LANCZOS)
            speed_box_tk = ImageTk.PhotoImage(s_img)
            sliders_canvas.create_image(s(100), s(70), image=speed_box_tk)
            
        if os.path.exists(asset_path("knob_transparent.png")):
            k_img = Image.open(asset_path("knob_transparent.png")).convert("RGBA")
            k_img = k_img.resize((s(26), s(26)), Image.LANCZOS)
            knob_tk = ImageTk.PhotoImage(k_img)
    except Exception as e:
        pass
    
    if 'global_speed_val' not in dir() or not isinstance(globals().get('global_speed_val'), float):
        global_speed_val = 1.0
    if 'global_ear_val' not in dir() or not isinstance(globals().get('global_ear_val'), float):
        global_ear_val = 0.25
    
    speed_knob = None
    ear_knob = None
    
    def update_custom_knobs():
        global speed_knob, ear_knob
        sp_x = s(35) + ((global_speed_val - 0.4) / 1.6) * s(130)
        if speed_knob is None:
            if knob_tk:
                speed_knob = sliders_canvas.create_image(sp_x, s(46), image=knob_tk)
            else:
                speed_knob = sliders_canvas.create_oval(sp_x-s(13), s(46)-s(13), sp_x+s(13), s(46)+s(13), fill="#3D251E", outline="#EADBC8", width=2)
        else:
            if knob_tk:
                sliders_canvas.coords(speed_knob, sp_x, s(46))
            else:
                sliders_canvas.coords(speed_knob, sp_x-s(13), s(46)-s(13), sp_x+s(13), s(46)+s(13))
            
        ear_x = s(35) + ((global_ear_val - 0.15) / 0.20) * s(130)
        if ear_knob is None:
            if knob_tk:
                ear_knob = sliders_canvas.create_image(ear_x, s(112), image=knob_tk)
            else:
                ear_knob = sliders_canvas.create_oval(ear_x-s(13), s(112)-s(13), ear_x+s(13), s(112)+s(13), fill="#3D251E", outline="#EADBC8", width=2)
        else:
            if knob_tk:
                sliders_canvas.coords(ear_knob, ear_x, s(112))
            else:
                sliders_canvas.coords(ear_knob, ear_x-s(13), s(112)-s(13), ear_x+s(13), s(112)+s(13))
            
    def on_sliders_click(event):
        global global_speed_val, global_ear_val
        x, y = event.x, event.y
        x = max(s(35), min(s(165), x))
        if y <= s(75):
            global_speed_val = round(0.4 + ((x - s(35)) / float(s(130))) * 1.6, 1)
            update_custom_knobs()
        else:
            global_ear_val = round(0.15 + ((x - s(35)) / float(s(130))) * 0.20, 2)
            update_custom_knobs()

    sliders_canvas.bind("<Button-1>", on_sliders_click)
    sliders_canvas.bind("<B1-Motion>", on_sliders_click)
    
    update_custom_knobs()
    
    kb_canvas = tk.Canvas(keyboard_frame, width=kb_canvas_w, height=kb_canvas_h, bg=MAIN_BG_COLOR, bd=0, highlightthickness=0)
    kb_canvas.pack(side=tk.RIGHT)

    global kb_bg_photo_global, kb_bg_pil_global
    try:
        from PIL import ImageEnhance, ImageDraw, Image
        kb_bg_pil_global = Image.open(asset_path("keyboard_bg.png")).convert("RGBA").resize((kb_canvas_w, kb_canvas_h), Image.LANCZOS)
        
        pass
    except:
        kb_bg_pil_global = None

    def create_rounded_rect(canvas, x1, y1, x2, y2, r, **kwargs):
        points = (
            x1+r, y1, x1+r, y1, x2-r, y1, x2-r, y1, x2, y1, x2, y1+r, x2, y1+r, 
            x2, y2-r, x2, y2-r, x2, y2, x2-r, y2, x2-r, y2, x1+r, y2, x1+r, y2, 
            x1, y2, x1, y2-r, x1, y2-r, x1, y1+r, x1, y1+r, x1, y1
        )
        return canvas.create_polygon(points, smooth=True, **kwargs)

    class CanvasKeyAdapter:
        def __init__(self, canvas, x, y, w, h, text, font, default_bg, default_fg, is_space=False, image_path=None, custom_bg_pil=None):
            self.canvas = canvas
            self.x = x
            self.y = y
            self.w = w
            self.h = h
            self.default_bg = default_bg
            self.default_fg = default_fg
            self.image_path = image_path
            self.custom_bg_pil = custom_bg_pil
            
            self.tk_img_normal = None
            self.tk_img_active = None
            
            if kb_bg_pil_global or self.custom_bg_pil:
                try:
                    from PIL import ImageEnhance, ImageDraw
                    if self.custom_bg_pil:
                        key_crop = self.custom_bg_pil.resize((w, h), Image.LANCZOS)
                    else:
                        key_crop = kb_bg_pil_global.crop((x, y, x+w, y+h))
                    
                    enhancer = ImageEnhance.Brightness(key_crop)
                    img_normal = enhancer.enhance(1.1)
                    
                    if self.default_bg not in ["#8B0000", "#1E4620", "#104E8B", "EXACT_IMAGE"]:
                        img_normal = Image.blend(img_normal, Image.new("RGBA", img_normal.size, (166, 124, 82, 255)), 0.4)
                        
                    draw_n = ImageDraw.Draw(img_normal)
                    if self.default_bg != "EXACT_IMAGE":
                        draw_n.line([(10, 2), (w-10, 2)], fill=(255, 255, 255, 120), width=1)
                        draw_n.rounded_rectangle((0, 0, w-1, h-1), radius=10, outline="#E6CBB3", width=2)
                        draw_n.rounded_rectangle((2, 2, w-3, h-3), radius=8, outline="#3D251E", width=1)
                    
                    if self.default_bg == "#8B0000":
                        img_normal = Image.blend(img_normal, Image.new("RGBA", img_normal.size, (139, 0, 0, 150)), 0.6)
                        
                    self.tk_img_normal = ImageTk.PhotoImage(img_normal)
                    
                    img_active = enhancer.enhance(0.7)
                    if self.default_bg == "#8B0000":
                        img_active = Image.blend(img_active, Image.new("RGBA", img_active.size, (255, 215, 0, 80)), 0.3)
                        
                    draw_a = ImageDraw.Draw(img_active)
                    draw_a.rounded_rectangle((0, 0, w-1, h-1), radius=10, outline="#FFD700", width=3)
                    self.tk_img_active = ImageTk.PhotoImage(img_active)
                    
                    self.shadow = None
                    self.rect = self.canvas.create_image(x + w/2, y + h/2, image=self.tk_img_normal)
                except Exception as e:
                    self.shadow = create_rounded_rect(self.canvas, x+2, y+4, x+w+2, y+h+4, 16, fill="#0A0503", outline="")
                    self.rect = create_rounded_rect(self.canvas, x, y, x+w, y+h, 16, fill=self.default_bg, outline="#8B5A2B", width=2)
            else:
                self.shadow = create_rounded_rect(self.canvas, x+2, y+4, x+w+2, y+h+4, 16, fill="#0A0503", outline="")
                self.rect = create_rounded_rect(self.canvas, x, y, x+w, y+h, 16, fill=self.default_bg, outline="#8B5A2B", width=2)
            
            self.text_id = None
            self.img_id = None
            self.tk_img = None
            
            if self.image_path and os.path.exists(self.image_path):
                try:
                    img = Image.open(self.image_path).convert("RGBA")
                    img = img.resize((int(w*0.5), int(h*0.5)), Image.LANCZOS)
                    self.tk_img = ImageTk.PhotoImage(img)
                    self.img_id = self.canvas.create_image(x + w/2, y + h/2, image=self.tk_img)
                except Exception as e:
                    pass
            elif not is_space and self.default_bg != "EXACT_IMAGE":
                self.text_id = self.canvas.create_text(x + w/2, y + h/2, text=text, font=font, fill=self.default_fg, justify="center")
                
            self.current_text = text
            self.bg = self.default_bg

        def config(self, **kwargs):
            if 'text' in kwargs and self.text_id:
                self.current_text = kwargs['text']
                self.canvas.itemconfig(self.text_id, text=self.current_text)
            if 'bg' in kwargs:
                self.bg = kwargs['bg']
                if self.tk_img_normal:
                    if self.bg == "#C5A059": 
                      self.canvas.itemconfig(self.rect, image=self.tk_img_active)
                    else:
                      self.canvas.itemconfig(self.rect, image=self.tk_img_normal)
                else:
                    self.canvas.itemconfig(self.rect, fill=self.bg)
                    if self.bg == "#C5A059": 
                        self.canvas.itemconfig(self.rect, outline="#FFD700", width=3)
                        if self.shadow: self.canvas.itemconfig(self.shadow, fill="#B8860B") 
                    else:
                        self.canvas.itemconfig(self.rect, outline="#8B5A2B", width=2)
                        if self.shadow: self.canvas.itemconfig(self.shadow, fill="#0A0503")
                    
        def configure(self, **kwargs):
            self.config(**kwargs)

    base_keys = keys_arabic if current_lang == "ar" else keys_english
    
    KEY_W = s(51)
    KEY_H = s(51)
    KEY_GAP_X = s(4)
    KEY_GAP_Y = s(4)
    KEY_START = s(5)
    
    for i, key in enumerate(base_keys):
        row = i // 12
        col = i % 12
        x = KEY_START + col * (KEY_W + KEY_GAP_X)
        y = KEY_START + row * (KEY_H + KEY_GAP_Y)
        btn = CanvasKeyAdapter(kb_canvas, x, y, KEY_W, KEY_H, key, ("Segoe UI", sf(13), "bold"), "#DFCEC4", "#3D251E")
        button_objects.append(btn)
        all_keys_mapped.append(("key", key))
        
    for p_btn in prediction_buttons:
        button_objects.append(p_btn)
        all_keys_mapped.append(("predict", p_btn.current_text))
        
    lang_text = "🌐"
    btn_lang = CanvasKeyAdapter(kb_canvas, KEY_START, s(170), s(100), KEY_H, lang_text, ("Segoe UI", sf(22)), "#DFCEC4", "#3D251E")
    button_objects.append(btn_lang)
    all_keys_mapped.append(("control", "English 🌐" if current_lang == "ar" else "عربي 🌐"))
    
    space_text = ""
    btn_space = CanvasKeyAdapter(kb_canvas, s(110), s(170), s(450), KEY_H, space_text, ("Segoe UI", sf(13)), "#DFCEC4", "#3D251E", is_space=True)
    button_objects.append(btn_space)
    all_keys_mapped.append(("control", "مسافة" if current_lang == "ar" else "Space"))
    
    btn_clear = CanvasKeyAdapter(kb_canvas, s(570), s(170), s(100), KEY_H, "", ("Segoe UI", sf(13), "bold"), "#DFCEC4", "#3D251E", image_path=asset_path("delete_icon.png"))
    button_objects.append(btn_clear)
    all_keys_mapped.append(("control", "مسح" if current_lang == "ar" else "Clear"))

    row4_keys_ar = ["مرحباً", "أنا بخير", "نعم", "أحتاج مساعدة"]
    row4_keys_en = ["Hello", "I am fine", "Yes", "Help Me"]
    row4_keys = row4_keys_ar if current_lang == "ar" else row4_keys_en
    for i, key in enumerate(row4_keys):
        x = KEY_START + i * (s(140) + KEY_GAP_X)
        btn = CanvasKeyAdapter(kb_canvas, x, s(225), s(140), KEY_H, key, ("Segoe UI", sf(14), "bold"), "#DFCEC4", "#3D251E")
        button_objects.append(btn)
        all_keys_mapped.append(("control", key))

    x_sound = KEY_START + 4 * (s(140) + KEY_GAP_X)
    btn_sound = CanvasKeyAdapter(kb_canvas, x_sound, s(225), s(70), KEY_H, "", ("Segoe UI", sf(14), "bold"), "#DFCEC4", "#3D251E", image_path=asset_path("speaker_icon.png"))
    button_objects.append(btn_sound)
    all_keys_mapped.append(("control", "SPEAK_TEXT"))

    social_keys_ar = ["💬", "✈️"]
    social_keys_en = ["💬", "✈️"]
    social_keys = social_keys_ar if current_lang == "ar" else social_keys_en
    
    wa_img = None
    tg_img = None
    try:
        from PIL import Image
        if os.path.exists(asset_path("wa_tight.png")): wa_img = Image.open(asset_path("wa_tight.png"))
        if os.path.exists(asset_path("tg_tight.png")): tg_img = Image.open(asset_path("tg_tight.png"))
    except:
        pass
        
    btn_wa = CanvasKeyAdapter(social_canvas, 0, 0, s(90), s(90), "", ("Segoe UI", sf(40)), "EXACT_IMAGE", "#FFFFFF", custom_bg_pil=wa_img)
    button_objects.append(btn_wa)
    all_keys_mapped.append(("control", "واتساب 💬" if current_lang == "ar" else "WhatsApp 💬"))
    
    btn_tg = CanvasKeyAdapter(social_canvas, s(100), 0, s(90), s(90), "", ("Segoe UI", sf(40)), "EXACT_IMAGE", "#FFFFFF", custom_bg_pil=tg_img)
    button_objects.append(btn_tg)
    all_keys_mapped.append(("control", "تيلجرام ✈️" if current_lang == "ar" else "Telegram ✈️"))


# =========================================================================
# 6b. إدارة جهات الاتصال 
# =========================================================================
def open_contacts_manager():
    manager_win = tk.Toplevel(root)
    manager_win.title("لوحة إدارة جهات الاتصال المتكاملة")
    manager_win.geometry(f"{s(700)}x{s(580)}")
    manager_win.configure(bg="#F5EBE6")
    manager_win.resizable(False, False)
    
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Treeview", 
                    background="#FFFFFF", 
                    foreground="#3D251E", 
                    rowheight=28, 
                    fieldbackground="#FFFFFF",
                    font=("Segoe UI", 10))
    style.map("Treeview", background=[("selected", "#9C745E")], foreground=[("selected", "#FFFFFF")])
    style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"), background="#DFCEC4", foreground="#3D251E")
    
    tk.Label(manager_win, text="تعديل حسابات التواصل للأطباء والمرافقين:", 
             font=("Segoe UI", 13, "bold"), bg="#F5EBE6", fg="#3D251E").pack(pady=12)
    
    form_frame = tk.Frame(manager_win, bg="#F5EBE6", bd=1, relief=tk.SOLID)
    form_frame.pack(pady=5, padx=20, fill=tk.X)
    
    tk.Label(form_frame, text="الاسم التوضيحي:", font=("Segoe UI", 10, "bold"), bg="#F5EBE6", fg="#3D251E").grid(row=0, column=0, sticky="w", padx=15, pady=8)
    ent_name = tk.Entry(form_frame, width=35, font=("Segoe UI", 11), bd=2, relief=tk.GROOVE)
    ent_name.grid(row=0, column=1, padx=15, pady=8, sticky="ew")
    
    tk.Label(form_frame, text="رقم الواتساب (مع رمز الدولة):", font=("Segoe UI", 10, "bold"), bg="#F5EBE6", fg="#3D251E").grid(row=1, column=0, sticky="w", padx=15, pady=8)
    ent_phone = tk.Entry(form_frame, width=35, font=("Segoe UI", 11), bd=2, relief=tk.GROOVE)
    ent_phone.grid(row=1, column=1, padx=15, pady=8, sticky="ew")
    
    tk.Label(form_frame, text="معرف التليجرام (chat_id):", font=("Segoe UI", 10, "bold"), bg="#F5EBE6", fg="#3D251E").grid(row=2, column=0, sticky="w", padx=15, pady=8)
    ent_tele_id = tk.Entry(form_frame, width=35, font=("Segoe UI", 11), bd=2, relief=tk.GROOVE)
    ent_tele_id.grid(row=2, column=1, padx=15, pady=8, sticky="ew")
    
    form_frame.columnconfigure(1, weight=1)
    
    btn_frame = tk.Frame(manager_win, bg="#F5EBE6")
    btn_frame.pack(pady=15)
    
    list_frame = tk.Frame(manager_win, bg="#F5EBE6")
    list_frame.pack(pady=5, padx=20, fill=tk.BOTH, expand=True)
    
    columns = ("name", "phone", "telegram")
    contacts_tree = ttk.Treeview(list_frame, columns=columns, show="headings", height=8)
    
    contacts_tree.heading("name", text="👤 الاسم")
    contacts_tree.heading("phone", text="📞 رقم الواتساب")
    contacts_tree.heading("telegram", text="✈️ معرف التليجرام (ID)")
    
    contacts_tree.column("name", width=150, anchor="center")
    contacts_tree.column("phone", width=180, anchor="center")
    contacts_tree.column("telegram", width=180, anchor="center")
    
    scrollbar = tk.Scrollbar(list_frame, orient=tk.VERTICAL, command=contacts_tree.yview)
    contacts_tree.configure(yscrollcommand=scrollbar.set)
    
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    contacts_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    
    contacts_tree.tag_configure("evenrow", background="#FFFFFF")
    contacts_tree.tag_configure("oddrow", background="#F2E6DF")
    
    contact_keys = list(CONTACTS.keys())
    
    def refresh_listbox():
        nonlocal contact_keys
        for item in contacts_tree.get_children():
            contacts_tree.delete(item)
            
        contact_keys = list(CONTACTS.keys())
        for i, name in enumerate(contact_keys):
            info = CONTACTS[name]
            phone = info['phone']
            tele_id = info.get('telegram_chat_id', '')
            
            row_tag = "evenrow" if i % 2 == 0 else "oddrow"
            contacts_tree.insert("", tk.END, values=(name, phone, tele_id), tags=(row_tag,))
    
    refresh_listbox()
    
    def load_selected_contact(event=None):
        selected = contacts_tree.selection()
        if selected:
            item_data = contacts_tree.item(selected[0])
            values = item_data["values"]
            if values:
                ent_name.delete(0, tk.END)
                ent_name.insert(0, values[0])
                ent_phone.delete(0, tk.END)
                ent_phone.insert(0, values[1])
                ent_tele_id.delete(0, tk.END)
                ent_tele_id.insert(0, str(values[2]))
    contacts_tree.bind("<<TreeviewSelect>>", load_selected_contact)
    
    def add_contact():
        name = ent_name.get().strip()
        phone = ent_phone.get().strip()
        tele_id = ent_tele_id.get().strip()
        if not name or not phone or not tele_id:
            messagebox.showwarning("تنبيه", "الرجاء تعبئة جميع الحقول")
            return
        if name in CONTACTS:
            messagebox.showwarning("تنبيه", f"جهة الاتصال '{name}' موجودة بالفعل. استخدم زر 'تحديث' لتعديلها.")
            return
        try:
            tele_id_int = int(tele_id)
        except ValueError:
            messagebox.showwarning("تنبيه", "معرف التليجرام يجب أن يكون رقماً صحيحاً")
            return
        CONTACTS[name] = {"phone": phone, "telegram_chat_id": tele_id_int}
        refresh_listbox()
        rebuild_keyboard()
        write_log(f"➕ إضافة جهة اتصال جديدة: {name} (واتس: {phone}, تليجرام ID: {tele_id_int})")
        messagebox.showinfo("تم", f"تمت إضافة {name} بنجاح")
        ent_name.delete(0, tk.END)
        ent_phone.delete(0, tk.END)
        ent_tele_id.delete(0, tk.END)
    
    def update_contact():
        name = ent_name.get().strip()
        phone = ent_phone.get().strip()
        tele_id = ent_tele_id.get().strip()
        if not name or not phone or not tele_id:
            messagebox.showwarning("تنبيه", "الرجاء تعبئة جميع الحقول")
            return
        if name not in CONTACTS:
            messagebox.showwarning("تنبهم", f"جهة الاتصال '{name}' غير موجودة. استخدم زر 'إضافة' لإنشائها.")
            return
        try:
            tele_id_int = int(tele_id)
        except ValueError:
            messagebox.showwarning("تنبيه", "معرف التليجرام يجب أن يكون رقماً صحيحاً")
            return
        old_phone = CONTACTS[name]['phone']
        old_id = CONTACTS[name]['telegram_chat_id']
        CONTACTS[name] = {"phone": phone, "telegram_chat_id": tele_id_int}
        refresh_listbox()
        rebuild_keyboard()
        write_log(f"✏️ تعديل جهة اتصال: {name} | الواتس: {old_phone} → {phone} | التليجرام ID: {old_id} → {tele_id_int}")
        messagebox.showinfo("تم", f"تم تعديل بيانات {name} بنجاح")
        ent_name.delete(0, tk.END)
        ent_phone.delete(0, tk.END)
        ent_tele_id.delete(0, tk.END)
    
    def delete_contact():
        selected = contacts_tree.selection()
        if not selected:
            messagebox.showwarning("تنبيه", "الرجاء اختيار جهة اتصال من الجدول لحذفها")
            return
        item_data = contacts_tree.item(selected[0])
        name_key = item_data["values"][0]
        
        confirm = messagebox.askyesno("تأكيد الحذف", f"هل أنت متأكد من حذف '{name_key}'؟")
        if confirm:
            del CONTACTS[name_key]
            refresh_listbox()
            rebuild_keyboard()
            write_log(f"➖ حذف جهة اتصال: {name_key}")
            messagebox.showinfo("تم", f"تم حذف {name_key}")
            ent_name.delete(0, tk.END)
            ent_phone.delete(0, tk.END)
            ent_tele_id.delete(0, tk.END)
    
    btn_add = tk.Button(btn_frame, text="➕ إضافة شخص جديد", font=("Segoe UI", 10, "bold"), 
                        bg="#4E3629", fg="white", width=16, bd=0, cursor="hand2", padx=5, pady=5)
    btn_add.pack(side=tk.LEFT, padx=8)
    btn_add.config(command=add_contact)
    
    btn_update = tk.Button(btn_frame, text="✏️ تحديث البيانات", font=("Segoe UI", 10, "bold"), 
                           bg="#8B5A2B", fg="white", width=16, bd=0, cursor="hand2", padx=5, pady=5)
    btn_update.pack(side=tk.LEFT, padx=8)
    btn_update.config(command=update_contact)
    
    btn_delete = tk.Button(btn_frame, text="🗑️ حذف المحدد", font=("Segoe UI", 10, "bold"), 
                           bg="#2B1A14", fg="white", width=16, bd=0, cursor="hand2", padx=5, pady=5)
    btn_delete.pack(side=tk.LEFT, padx=8)
    btn_delete.config(command=delete_contact)

# =========================================================================
# 7. دوال تغيير اللغة وتحديث واجهة المستخدم
# =========================================================================
def update_ui_language():
    global current_lang, patient_names
    if current_lang == "ar":
        lbl_patient_title.config(text="اختر المريض: 👥")
        lbl_patient_title.pack(anchor="e")
        manage_canvas.itemconfig(manage_text_id, text="إدارة جهات الاتصال 📝")
        lbl_notif_title.config(text="مستشعر الطوارئ")
        if lbl_notif_count.cget("text") == "System Ready" or lbl_notif_count.cget("text") == "النظام جاهز":
            lbl_notif_count.config(text="النظام جاهز")
        lbl_indep_notif.config(text="إشعار مستقل")
        
        patient_names = [f"{p['name']} - غرفة {p['room']}" for p in PATIENTS_LIST]
        
        text_canvas.coords(text_item_id, text_canvas_w - s(25), text_canvas_h // 2)
        text_canvas.itemconfig(text_item_id, anchor="e")
    else:
        lbl_patient_title.config(text="👥 Select Patient:")
        lbl_patient_title.pack(anchor="w")
        manage_canvas.itemconfig(manage_text_id, text="Contacts Management 📝")
        lbl_notif_title.config(text="Emergency Sensor")
        if lbl_notif_count.cget("text") == "النظام جاهز" or lbl_notif_count.cget("text") == "System Ready":
            lbl_notif_count.config(text="System Ready")
        lbl_indep_notif.config(text="Emergency Panel")
        
        patient_names = [f"{p['name']} - Room {p['room']}" for p in PATIENTS_LIST]
        
        text_canvas.coords(text_item_id, s(25), text_canvas_h // 2)
        text_canvas.itemconfig(text_item_id, anchor="w")
        
    dropdown_menu.delete(0, 'end')
    for p_name in patient_names:
        dropdown_menu.add_command(label=p_name, command=lambda n=p_name: update_canvas_and_trigger(n))
        
    try:
        idx = PATIENTS_LIST.index(selected_patient)
    except:
        idx = 0
    selected_patient_var.set(patient_names[idx])
    combo_canvas.itemconfig(text_id, text=patient_names[idx])
    on_patient_select()

def change_language_from_settings(event=None):
    global current_lang
    new_lang = lang_var.get()
    if new_lang == "العربية":
        current_lang = "ar"
    else:
        current_lang = "en"
    update_ui_language()
    text_var.set("")
    rebuild_keyboard()
    refresh_prediction_labels()

# =========================================================================
# 8. دوال الإرسال والتنبيه العاجل
# =========================================================================
emergency_last_time = 0
EMERGENCY_COOLDOWN = 8

def send_emergency_alert():
    global emergency_last_time
    current_time = time.time()
    if current_time - emergency_last_time < EMERGENCY_COOLDOWN:
        show_independent_notification("⚠️ انتظر قليلاً قبل إرسال تنبيه جديد", 3000, "#721C24")
        return
    if selected_patient is None:
        show_independent_notification("⚠️ الرجاء اختيار المريض أولاً", 3000, "#721C24")
        return
        
    emergency_last_time = current_time
    current_text = text_var.get()
    if not current_text.strip():
        current_text = "المريض بحاجة إلى مساعدة فورية وعاجلة"
        
    emergency_message = f"""🚨 🚨 🚨 تنبيه عاجل 🚨 🚨 🚨
المريض: {selected_patient['name']}
الغرفة: {selected_patient['room']}
📝 الرسالة: {current_text}
⚠️ يرجى التوجه إلى الغرفة فوراً ⚠️
⏰ الوقت: {time.strftime('%I:%M %p')}"""

    write_log(f"🚨🚨🚨 تنبيه عاجل | المريض: {selected_patient['name']} | الغرفة: {selected_patient['room']} | الرسالة: {current_text}")
    threading.Thread(target=play_emergency_sound, daemon=True).start()
    show_independent_notification(f"🚨 جاري إرسال تنبيه عاجل للمريض {selected_patient['name']}... 🚨", 4000, "#721C24")
    
    for person_name, person_info in CONTACTS.items():
        if "طبيب" not in person_name and "ممرض" not in person_name:
            continue
        try:
            url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
            chat_id = person_info.get("telegram_chat_id")
            if chat_id is None: continue
            
            def send_telegram(p_name, c_id):
                try:
                    response = requests.post(url, data={"chat_id": c_id, "text": emergency_message}, timeout=10)
                    if response.status_code == 200 and response.json().get("ok"):
                        write_log(f"✅ نجاح إرسال تنبيه عاجل عبر تليجرام إلى: {p_name}")
                    else:
                        write_log(f"❌ فشل إرسال تنبيه عاجل عبر تليجرام إلى: {p_name}")
                except Exception as e:
                    write_log(f"❌ خطأ في تليجرام (تنبيه عاجل) لـ {p_name}: {e}")
                    
            threading.Thread(target=send_telegram, args=(person_name, chat_id), daemon=True).start()
        except Exception as e:
            write_log(f"❌ خطأ في إعداد تليجرام (تنبيه عاجل) لـ {person_name}: {e}")
            

def execute_social_send(person_name, platform, message_text):
    if not message_text.strip():
        show_independent_notification("⚠️ لا يوجد نص مكتوب لإرساله", 4000, "#721C24")
        return
    write_log(f"📤 بدء إرسال عبر {platform} إلى: {person_name} | النص: {message_text[:100]}{'...' if len(message_text)>100 else ''}")
    
    try:
        if platform == "whatsapp":
            try:
                phone = CONTACTS[person_name]["phone"].strip().replace("+", "").replace(" ", "")
                message = f"🚨 رسالة من المريض:\n{message_text}"
                show_independent_notification(f"📲 جاري إرسال واتساب إلى {person_name}...", 3000, "#1E4620")

                url = f"{GREEN_API_URL}/waInstance{GREEN_API_INSTANCE}/sendMessage/{GREEN_API_TOKEN}"
                chat_id = f"{phone}@c.us"
                payload = {"chatId": chat_id, "message": message}
                write_log(f"📡 إرسال واتساب | chatId: {chat_id}")
                response = requests.post(url, json=payload, timeout=15)
                resp_json = response.json()
                write_log(f"📡 استجابة Green API: status={response.status_code} | {str(resp_json)[:200]}")

                if response.status_code == 200 and resp_json.get("idMessage"):
                    show_rich_notification(platform, person_name, message_text, success=True)
                    write_log(f"✅ نجاح إرسال واتساب إلى: {person_name}")
                else:
                    error_desc = resp_json.get('message', str(resp_json)[:80])
                    show_rich_notification(platform, person_name, f"فشل: {error_desc[:50]}", success=False)
                    write_log(f"❌ فشل Green API لـ {person_name}: {error_desc}")
            except requests.exceptions.ConnectionError as e:
                show_rich_notification(platform, person_name, "لا يوجد اتصال بالإنترنت", success=False)
                write_log(f"❌ خطأ اتصال واتساب لـ {person_name}: {e}")
            except Exception as e:
                show_rich_notification(platform, person_name, f"خطأ: {str(e)[:40]}", success=False)
                write_log(f"❌ خطأ واتساب لـ {person_name}: {type(e).__name__}: {e}")

        elif platform == "telegram":
            try:
                show_independent_notification(f"📤 جاري إرسال تليجرام إلى {person_name}...", 3000, "#1E4620")
                url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
                chat_id = CONTACTS[person_name].get("telegram_chat_id")
                if chat_id is None:
                    show_rich_notification(platform, person_name, "لا يوجد chat_id", success=False)
                    write_log(f"❌ فشل إرسال تليجرام إلى {person_name}: chat_id غير موجود")
                    return
                write_log(f"📡 إرسال تليجرام | chat_id: {chat_id} | URL: {url[:60]}")
                response = requests.post(
                    url,
                    json={"chat_id": chat_id, "text": f"🚨 رسالة من المريض:\n{message_text}"},
                    timeout=15
                )
                resp_json = response.json()
                write_log(f"📡 استجابة تليجرام: status={response.status_code} | ok={resp_json.get('ok')} | {str(resp_json)[:200]}")
                if response.status_code == 200 and resp_json.get("ok"):
                    show_rich_notification(platform, person_name, message_text, success=True)
                    write_log(f"✅ نجاح إرسال تليجرام إلى: {person_name}")
                else:
                    error_desc = resp_json.get('description', 'خطأ غير معروف')
                    show_rich_notification(platform, person_name, f"فشل: {error_desc[:50]}", success=False)
                    write_log(f"❌ فشل إرسال تليجرام إلى {person_name}: {error_desc}")
            except requests.exceptions.ConnectionError as e:
                show_rich_notification(platform, person_name, "لا يوجد اتصال بالإنترنت", success=False)
                write_log(f"❌ خطأ اتصال تليجرام لـ {person_name}: {e}")
            except requests.exceptions.Timeout as e:
                show_rich_notification(platform, person_name, "انتهت مهلة الاتصال", success=False)
                write_log(f"❌ انتهت مهلة تليجرام لـ {person_name}: {e}")
            except Exception as e:
                show_rich_notification(platform, person_name, f"خطأ تليجرام: {str(e)[:40]}", success=False)
                write_log(f"❌ خطأ تليجرام أثناء الإرسال لـ {person_name}: {type(e).__name__}: {e}")
    except Exception as e:
        write_log(f"❌ خطأ غير متوقع في نظام الإرسال الخارجي: {type(e).__name__}: {e}")

# =========================================================================
# 8b. نظام استقبال الرسائل الواردة (تليجرام + واتساب)
# =========================================================================
telegram_last_update_id = 0
incoming_polling_active = True

def init_telegram_offset():
    global telegram_last_update_id
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates"
        params = {"offset": -1, "limit": 1}
        response = requests.get(url, params=params, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if data.get("ok") and data.get("result"):
                telegram_last_update_id = data["result"][-1]["update_id"]
                write_log(f"✅ تهيئة تليجرام offset: {telegram_last_update_id}")
    except Exception as e:
        write_log(f"⚠️ تعذر تهيئة offset تليجرام: {e}")

def check_telegram_messages():
    global telegram_last_update_id
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates"
        params = {"offset": telegram_last_update_id + 1, "timeout": 3, "limit": 5}
        response = requests.get(url, params=params, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if data.get("ok") and data.get("result"):
                for update in data["result"]:
                    telegram_last_update_id = update["update_id"]
                    message = update.get("message", {})
                    chat_id = message.get("chat", {}).get("id")
                    text = message.get("text", "")
                    
                    if text and chat_id:
                        contact_name = None
                        for name, info in CONTACTS.items():
                            if info.get("telegram_chat_id") == chat_id:
                                contact_name = name
                                break
                        
                        if contact_name:
                            root.after(0, lambda cn=contact_name, t=text: show_incoming_message(cn, t, "telegram"))
                            write_log(f"📨 رسالة تليجرام واردة من {contact_name}: {text[:100]}")
    except Exception as e:
        pass

def check_whatsapp_messages():
    for _ in range(10):
        try:
            url = f"{GREEN_API_URL}/waInstance{GREEN_API_INSTANCE}/receiveNotification/{GREEN_API_TOKEN}"
            response = requests.get(url, timeout=15)
            if response.status_code != 200:
                break
            data = response.json()
            if not data:
                break
            
            receipt_id = data.get("receiptId")
            body = data.get("body", {})
            type_webhook = body.get("typeWebhook", "")
            
            if type_webhook == "incomingMessageReceived":
                message_data = body.get("messageData", {})
                sender_data = body.get("senderData", {})
                sender_phone = sender_data.get("sender", "").replace("@c.us", "")
                
                text = ""
                msg_type = message_data.get("typeMessage", "")
                if msg_type == "textMessage":
                    text = message_data.get("textMessageData", {}).get("textMessage", "")
                elif msg_type == "extendedTextMessage":
                    text = message_data.get("extendedTextMessageData", {}).get("text", "")
                elif msg_type == "quotedMessage":
                    quoted = message_data.get("quotedMessage", {})
                    ext_data = message_data.get("extendedTextMessageData", {})
                    text = ext_data.get("text", "") or quoted.get("caption", "")
                elif msg_type == "imageMessage":
                    text = message_data.get("imageMessageData", {}).get("caption", "📷 صورة")
                elif msg_type == "videoMessage":
                    text = message_data.get("videoMessageData", {}).get("caption", "🎥 فيديو")
                elif msg_type == "documentMessage":
                    text = "📎 مستند"
                elif msg_type == "audioMessage" or msg_type == "stickerMessage":
                    text = "🎵 رسالة صوتية" if msg_type == "audioMessage" else "😊 ملصق"
                
                if text:
                    contact_name = None
                    for name, info in CONTACTS.items():
                        if info.get("phone") == sender_phone:
                            contact_name = name
                            break
                    
                    if contact_name:
                        root.after(0, lambda cn=contact_name, t=text: show_incoming_message(cn, t, "whatsapp"))
                        write_log(f"📨 واتساب وارد من {contact_name} ({sender_phone}): {text[:100]}")
            
            if receipt_id:
                try:
                    del_url = f"{GREEN_API_URL}/waInstance{GREEN_API_INSTANCE}/deleteNotification/{GREEN_API_TOKEN}/{receipt_id}"
                    requests.delete(del_url, timeout=5)
                except:
                    pass
        except:
            break

def play_incoming_sound():
    try:
        winsound.Beep(800, 150)
        time.sleep(0.1)
        winsound.Beep(1000, 150)
        time.sleep(0.1)
        winsound.Beep(1200, 200)
    except:
        pass

def show_incoming_message(contact_name, message_text, platform):
    platform_info = {
        "whatsapp": {"name": "واتساب", "icon": "💬", "color": "#1E4620"},
        "telegram": {"name": "تليجرام", "icon": "✈️", "color": "#104E8B"}
    }.get(platform, {"name": platform, "icon": "📱", "color": "#5C3A21"})
    
    threading.Thread(target=play_incoming_sound, daemon=True).start()
    
    notif_win = tk.Toplevel(root)
    notif_win.overrideredirect(True)
    notif_win.configure(bg=platform_info['color'])
    notif_win.attributes('-topmost', True)
    
    root.update_idletasks()
    root_x = root.winfo_x()
    root_y = root.winfo_y()
    root_width = root.winfo_width()
    
    notif_width = s(520)
    notif_height = s(180)
    x_pos = root_x + (root_width // 2) - (notif_width // 2)
    y_pos = root_y + s(25)
    
    notif_win.geometry(f"{notif_width}x{notif_height}+{x_pos}+{y_pos}")
    
    inner = tk.Frame(notif_win, bg=platform_info['color'])
    inner.pack(fill=tk.BOTH, expand=True, padx=s(15), pady=s(10))
    
    header_text = f"📨 رسالة واردة عبر {platform_info['name']}"
    tk.Label(inner, text=header_text, font=("Segoe UI", sf(13), "bold"),
             bg=platform_info['color'], fg="#FFFFFF").pack(anchor="e", pady=(0, s(5)))
    
    tk.Frame(inner, bg="#FFFFFF", height=2).pack(fill=tk.X, pady=s(3))
    
    sender_text = f"{platform_info['icon']} من: {contact_name}"
    tk.Label(inner, text=sender_text, font=("Segoe UI", sf(12), "bold"),
             bg=platform_info['color'], fg="#F5EBE6").pack(anchor="e", pady=(s(3), 0))
    
    display_text = message_text[:120] + ('...' if len(message_text) > 120 else '')
    tk.Label(inner, text=f"📝 {display_text}", font=("Segoe UI", sf(11)),
             bg=platform_info['color'], fg="#F5EBE6", wraplength=s(470),
             justify=tk.RIGHT).pack(anchor="e", pady=s(3))
    
    tk.Label(inner, text=f"⏰ {time.strftime('%I:%M %p')}", font=("Segoe UI", sf(10)),
             bg=platform_info['color'], fg="#C5A059").pack(anchor="e")
    
    progress = ttk.Progressbar(notif_win, length=notif_width - s(30), mode='determinate')
    progress.pack(side=tk.BOTTOM, pady=s(5))
    
    duration = 8000
    def animate_progress(step=0, steps=80):
        try:
            if notif_win and notif_win.winfo_exists():
                progress['value'] = (step / steps) * 100
                if step < steps:
                    root.after(int(duration / steps), animate_progress, step + 1, steps)
                else:
                    if notif_win and notif_win.winfo_exists():
                        notif_win.destroy()
        except:
            pass
    
    animate_progress(0, 80)
    
    # توليد ردود ذكية بالذكاء الاصطناعي
    if ai_engine and ai_engine.enabled:
        threading.Thread(
            target=_generate_smart_replies_async,
            args=(contact_name, message_text, platform),
            daemon=True
        ).start()

def start_message_polling():
    init_telegram_offset()
    
    def poll_loop():
        while incoming_polling_active:
            try:
                check_telegram_messages()
            except:
                pass
            try:
                check_whatsapp_messages()
            except:
                pass
            time.sleep(5)
    
    polling_thread = threading.Thread(target=poll_loop, daemon=True)
    polling_thread.start()
    write_log("🔄 بدء مراقبة الرسائل الواردة (تليجرام + واتساب) - بدون نطق صوتي للإشعارات")

# =========================================================================
# 9. محرك تتبع العين والوميض -  (تسريع الرجوع + ضبط الطوارئ)
# =========================================================================
camera = cv2.VideoCapture(0)
mp_face_mesh = mp.solutions.face_mesh
face_mesh = mp_face_mesh.FaceMesh(max_num_faces=1, refine_landmarks=True, min_detection_confidence=0.6, min_tracking_confidence=0.6)

EYE_CLOSED_THRESHOLD = 0.23

state = {
    "key_index": 0,
    "last_move_time": time.time(),
    "left_closed_frames": 0,
    "right_closed_frames": 0,
    "both_closed_frames": 0,
    "action_processed": False,
    "warning_triggered": False,
    "emergency_sent": False
}

LEFT_EYE_LANDMARKS = [362, 385, 387, 263, 373, 380]
RIGHT_EYE_LANDMARKS = [33, 160, 158, 133, 153, 144]

def calculate_ear(eye_landmarks, mesh_points):
    try:
        p1, p2, p3, p4, p5, p6 = [np.array([mesh_points[i][0], mesh_points[i][1]]) for i in eye_landmarks]
        vertical_1 = np.linalg.norm(p2 - p6)
        vertical_2 = np.linalg.norm(p3 - p5)
        horizontal = np.linalg.norm(p1 - p4)
        return (vertical_1 + vertical_2) / (2.0 * horizontal)
    except:
        return 0.3

def refresh_prediction_labels():
    global smart_reply_context
    smart_reply_context = None  # إلغاء وضع الرد الذكي عند الكتابة العادية
    preds = get_predictions(text_var.get(), current_lang)
    for i, p_text in enumerate(preds):
        prediction_buttons[i].config(text=p_text)
        if keyboard_mode == "letters":
            pred_indices = [j for j, (t, v) in enumerate(all_keys_mapped) if t == "predict"]
            if i < len(pred_indices):
                all_keys_mapped[pred_indices[i]] = ("predict", p_text)
    # بدء التكملة الذكية غير المتزامنة
    if ai_engine and ai_engine.enabled and keyboard_mode == "letters":
        current_text = text_var.get()
        if current_text.strip():
            threading.Thread(target=_fetch_ai_predictions,
                             args=(current_text, current_lang), daemon=True).start()

def _fetch_ai_predictions(text, lang):
    """جلب تنبؤات ذكية من Gemini في الخلفية"""
    try:
        patient_name = selected_patient['name'] if selected_patient else ""
        room = selected_patient['room'] if selected_patient else ""
        preds = ai_engine.get_smart_predictions(text, lang, patient_name, room)
        # فقط حدّث إذا لم يتغير النص أثناء الانتظار
        if preds and text_var.get() == text:
            root.after(0, lambda p=preds: _update_ai_predictions(p))
    except Exception:
        pass

def _update_ai_predictions(preds):
    """تحديث أزرار التنبؤ باقتراحات AI"""
    if smart_reply_context:
        return  # لا تتجاوز الردود الذكية
    for i, p_text in enumerate(preds):
        if i < len(prediction_buttons):
            prediction_buttons[i].config(text=p_text)
            if keyboard_mode == "letters":
                pred_indices = [j for j, (t, v) in enumerate(all_keys_mapped) if t == "predict"]
                if i < len(pred_indices):
                    all_keys_mapped[pred_indices[i]] = ("predict", p_text)

def _generate_smart_replies_async(contact_name, message_text, platform):
    """توليد ردود ذكية على رسالة واردة في الخلفية"""
    try:
        patient_name = selected_patient['name'] if selected_patient else ""
        replies = ai_engine.generate_smart_replies(
            message_text, contact_name, current_lang, patient_name
        )
        if replies:
            root.after(0, lambda: _show_smart_reply_options(contact_name, platform, replies))
    except Exception:
        pass

def _show_smart_reply_options(contact_name, platform, replies):
    """عرض الردود الذكية في أزرار التنبؤ"""
    global smart_reply_context
    smart_reply_context = {
        'platform': platform,
        'sender': contact_name,
        'replies': replies
    }
    for i, reply_text in enumerate(replies[:3]):
        if i < len(prediction_buttons):
            display = f"↩️ {reply_text}"
            prediction_buttons[i].config(text=display)
            if keyboard_mode == "letters":
                pred_indices = [j for j, (t, v) in enumerate(all_keys_mapped) if t == "predict"]
                if i < len(pred_indices):
                    all_keys_mapped[pred_indices[i]] = ("predict", display)
    platform_name = "واتساب" if platform == "whatsapp" else "تليجرام"
    if current_lang == "ar":
        show_independent_notification(
            f"💡 اختر رداً ذكياً للرد على {contact_name} عبر {platform_name}", 5000, "#5C3A21")
    else:
        show_independent_notification(
            f"💡 Select a smart reply for {contact_name} via {platform_name}", 5000, "#5C3A21")

rebuild_keyboard()
refresh_prediction_labels()


def update_engine():
    global current_lang, keyboard_mode, pending_platform
    ret, frame = camera.read()
    if not ret:
        root.after(10, update_engine)
        return

    frame = cv2.flip(frame, 1)
    h, w, _ = frame.shape
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = face_mesh.process(rgb_frame)

    current_time = time.time()
    step_duration = global_speed_val

    if current_time - state["last_move_time"] >= step_duration:
        state["last_move_time"] = current_time
        if button_objects:
            prev_btn = button_objects[state["key_index"]]
            p_type, p_val = all_keys_mapped[state["key_index"]]
            if p_type == "control":
                if "🚨" in p_val or "Emergency" in p_val: prev_bg = "#8B0000"
                elif "💬" in p_val or "WhatsApp" in p_val: prev_bg = "#1E4620"
                elif "✈️" in p_val or "Telegram" in p_val: prev_bg = "#104E8B"
                else: prev_bg = "#DFCEC4"
            elif p_type == "predict" or keyboard_mode == "select_contact":
                prev_bg = "#EADBC8"
            else:
                prev_bg = "#DFCEC4"
            prev_btn.config(bg=prev_bg, relief=tk.RAISED)
            
            state["key_index"] = (state["key_index"] + 1) % len(button_objects)
            button_objects[state["key_index"]].config(bg="#C5A059", relief=tk.SOLID)

    if results.multi_face_landmarks:
        mesh_points = [[int(l.x * w), int(l.y * h)] for l in results.multi_face_landmarks[0].landmark]
        left_ear = calculate_ear(LEFT_EYE_LANDMARKS, mesh_points)
        right_ear = calculate_ear(RIGHT_EYE_LANDMARKS, mesh_points)
        
        left_closed = left_ear < EYE_CLOSED_THRESHOLD
        right_closed = right_ear < EYE_CLOSED_THRESHOLD
        both_closed = left_closed and right_closed
        
        if both_closed:
            state["both_closed_frames"] += 1
            state["left_closed_frames"] = 0
            state["right_closed_frames"] = 0
            state["action_processed"] = False
            
            progress_width = min(s(250), int((state["both_closed_frames"] / 90.0) * s(250)))
            notif_progress_canvas.coords(notif_rect, 0, 0, progress_width, s(12))
            
            if state["both_closed_frames"] >= 70 and not state["warning_triggered"]:
                state["warning_triggered"] = True
                threading.Thread(target=play_emergency_warning, daemon=True).start()
            
            if state["both_closed_frames"] >= 90 and not state["emergency_sent"]:
                state["emergency_sent"] = True
                send_emergency_alert()
                state["both_closed_frames"] = 0
                state["warning_triggered"] = False
                notif_progress_canvas.coords(notif_rect, 0, 0, 0, s(12))
                
        elif left_closed and not right_closed:
            state["left_closed_frames"] += 1
            state["right_closed_frames"] = 0
            state["both_closed_frames"] = 0
            state["action_processed"] = False
            state["warning_triggered"] = False
            state["emergency_sent"] = False
            notif_progress_canvas.coords(notif_rect, 0, 0, 0, s(12))
            
        elif right_closed and not left_closed:
            state["right_closed_frames"] += 1
            state["left_closed_frames"] = 0
            state["both_closed_frames"] = 0
            state["action_processed"] = False
            state["warning_triggered"] = False
            state["emergency_sent"] = False
            notif_progress_canvas.coords(notif_rect, 0, 0, 0, s(12))
            
        else:
            if not state["action_processed"] and not state["emergency_sent"]:
                if state["both_closed_frames"] >= 3:
                    frames = state["both_closed_frames"]
                    
                    if 8 <= frames <= 25:
                        for _ in range(4):
                            if button_objects:
                                prev_btn = button_objects[state["key_index"]]
                                p_type, p_val = all_keys_mapped[state["key_index"]]
                                if p_type == "control":
                                    if "🚨" in p_val or "Emergency" in p_val: prev_bg = "#8B0000"
                                    elif "💬" in p_val or "WhatsApp" in p_val: prev_bg = "#1E4620"
                                    elif "✈️" in p_val or "Telegram" in p_val: prev_bg = "#104E8B"
                                    else: prev_bg = "#DFCEC4"
                                elif p_type == "predict" or keyboard_mode == "select_contact":
                                    prev_bg = "#EADBC8"
                                else:
                                    prev_bg = "#DFCEC4"
                                prev_btn.config(bg=prev_bg, relief=tk.RAISED)
                                state["key_index"] = (state["key_index"] - 1) % len(button_objects)
                        button_objects[state["key_index"]].config(bg="#C5A059", relief=tk.SOLID)
                        play_single_back()
                    
                    elif 3 <= frames <= 15:
                        if state["key_index"] < len(all_keys_mapped):
                            key_type, val_current = all_keys_mapped[state["key_index"]]
                            current_text = text_var.get()
                            
                            if keyboard_mode == "select_contact":
                                if key_type == "contact_name":
                                    keyboard_mode = "letters"
                                    rebuild_keyboard()
                                    refresh_prediction_labels()
                                    threading.Thread(target=execute_social_send, args=(val_current, pending_platform, current_text), daemon=True).start()
                                elif key_type == "cancel_contact":
                                    keyboard_mode = "letters"
                                    rebuild_keyboard()
                                    refresh_prediction_labels()
                                    play_back_sound()
                            elif keyboard_mode == "letters":
                                if key_type == "key":
                                    save_to_history()
                                    text_var.set(current_text + val_current)
                                    refresh_prediction_labels()
                                elif key_type == "predict":
                                    if val_current != "...":
                                        if smart_reply_context and val_current.startswith("↩️ "):
                                            # وضع الرد الذكي - إرسال الرد
                                            ctx = smart_reply_context
                                            smart_reply_context = None
                                            reply_text = val_current.replace("↩️ ", "", 1)
                                            threading.Thread(
                                                target=execute_social_send,
                                                args=(ctx['sender'], ctx['platform'], reply_text),
                                                daemon=True
                                            ).start()
                                            if current_lang == "ar":
                                                show_independent_notification(f"📤 جاري إرسال الرد إلى {ctx['sender']}...", 3000, "#1E4620")
                                            else:
                                                show_independent_notification(f"📤 Sending reply to {ctx['sender']}...", 3000, "#1E4620")
                                            refresh_prediction_labels()
                                        else:
                                            save_to_history()
                                            words = current_text.strip().split(" ")
                                            if words: words.pop()
                                            new_base = " ".join(words)
                                            spacer = " " if new_base else ""
                                            text_var.set(new_base + spacer + str(val_current) + " ")
                                            refresh_prediction_labels()
                                elif key_type == "control":
                                    if val_current in ["مسافة", "Space"]:
                                        save_to_history()
                                        text_var.set(current_text + " ")
                                    elif val_current in ["Clear", "مسح"]:
                                        save_to_history()
                                        text_var.set("")
                                        refresh_prediction_labels()
                                        play_delete_sound()
                                    elif val_current in ["English 🌐", "عربي 🌐"]:
                                        current_lang = "en" if current_lang == "ar" else "ar"
                                        lang_var.set("العربية" if current_lang == "ar" else "English")
                                        update_ui_language()
                                        text_var.set("")
                                        rebuild_keyboard()
                                        refresh_prediction_labels()
                                    elif val_current in ["واتساب 💬", "WhatsApp 💬"]:
                                        if current_text.strip():
                                            keyboard_mode = "select_contact"
                                            pending_platform = "whatsapp"
                                            rebuild_keyboard()
                                            state["key_index"] = 0
                                            show_independent_notification("💬 اختر جهة الاتصال لإرسال واتساب", 3000, "#1E4620")
                                        else:
                                            show_independent_notification("⚠️ المربع فارغ! اكتب رسالة أولاً", 3000, "#721C24")
                                    elif val_current in ["تيلجرام ✈️", "Telegram ✈️"]:
                                        if current_text.strip():
                                            keyboard_mode = "select_contact"
                                            pending_platform = "telegram"
                                            rebuild_keyboard()
                                            state["key_index"] = 0
                                            show_independent_notification("✈️ اختر جهة الاتصال لإرسال تليجرام", 3000, "#104E8B")
                                        else:
                                            show_independent_notification("⚠️ المربع فارغ! اكتب رسالة أولاً", 3000, "#721C24")
                                    elif val_current in ["تنبيه عاجل 🚨", "Emergency 🚨"]:
                                        pass
                                    elif val_current == "SPEAK_TEXT":
                                        spoken_text = text_var.get().strip()
                                        if spoken_text:
                                            voice_sys.speak(spoken_text, current_lang)
                                            show_independent_notification("🔊 جاري قراءة النص..." if current_lang == "ar" else "🔊 Reading text aloud...", 3000, "#5C3A21")
                                        else:
                                            show_independent_notification("⚠️ لا يوجد نص للقراءة" if current_lang == "ar" else "⚠️ No text to read", 3000, "#721C24")
                                    else:
                                        save_to_history()
                                        text_var.set(current_text + " " + val_current + " ")
                                        refresh_prediction_labels()
                            play_click()
                            
                if state["right_closed_frames"] >= 3 and state["right_closed_frames"] <= 15:
                    save_to_history()
                    current_text = text_var.get()
                    if current_text:
                        text_var.set(current_text[:-1])
                        refresh_prediction_labels()
                        play_delete_sound()
                
                if state["left_closed_frames"] >= 3 and state["left_closed_frames"] <= 15:
                    trigger_undo()
            
            state["action_processed"] = True
            state["left_closed_frames"] = 0
            state["right_closed_frames"] = 0
            if state["both_closed_frames"] < 90:
                state["both_closed_frames"] = 0
            else:
                state["both_closed_frames"] = 0
                state["emergency_sent"] = False
                notif_progress_canvas.coords(notif_rect, 0, 0, 0, s(12))
            state["warning_triggered"] = False

    cv2image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA)
    img = Image.fromarray(cv2image)
    img = img.resize((s(310), s(210)))
    imgtk = ImageTk.PhotoImage(image=img)
    video_label.imgtk = imgtk
    video_label.configure(image=imgtk)
    
    root.after(10, update_engine)

def on_closing():
    global incoming_polling_active
    incoming_polling_active = False
    write_log_separator()
    write_log("🛑 إغلاق البرنامج")
    write_log_separator()
    camera.release()
    face_mesh.close()
    cv2.destroyAllWindows()
    root.destroy()

root.protocol("WM_DELETE_WINDOW", on_closing)

# =========================================================================
# 10. تشغيل التطبيق
# =========================================================================
if __name__ == "__main__":
    update_ui_language()
    start_message_polling()
    update_engine()
    
    root.mainloop()