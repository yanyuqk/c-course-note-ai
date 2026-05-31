# ===================== 【最优先】高DPI感知 + 警告过滤 =====================
import os
import sys
import platform
import warnings
import json

warnings.filterwarnings("ignore", message="Advanced encoding .* not implemented yet")
warnings.filterwarnings("ignore", category=DeprecationWarning)

if platform.system() == "Windows":
    import ctypes

    try:
        ctypes.windll.shcore.SetProcessDpiAwarenessContext(-4)
    except:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except:
            try:
                ctypes.windll.user32.SetDPIAware()
            except:
                pass

os.environ["PYTHONUTF8"] = "1"
os.environ["PYTHONIOENCODING"] = "utf-8"
if sys.version_info >= (3, 7):
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')

# ===================== 正式导入依赖 =====================
import tempfile
import wave
import subprocess
import time
import threading
import mss
import base64
import numpy as np
import soundcard as sc
from PIL import ImageEnhance, Image
from datetime import datetime
from openai import OpenAI
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

try:
    import imagehash

    HASH_DEDUPLICATION_ENABLE = True
except:
    HASH_DEDUPLICATION_ENABLE = False
    print("[提示] 未安装imagehash，执行 pip install imagehash 开启图片去重")

# ===================== 配置文件路径（自动保存设置） =====================
CONFIG_PATH = "c_note_config.json"

# ===================== 【按要求配置】模型白名单 仅保留mimo-v2.5 =====================
FORBIDDEN_MODELS = {"squirtle", "deepseek", "kimi", "llama", "gemma", "mistral"}
ALLOWED_MULTIMODAL_MODELS = {
    "qwen3-next", "glm5", "glm4.7", "qwen-v", "glm-v", "vision", "multimodal",
    "mimo-v2.5"
}

# ===================== 全局配置（自动从文件加载） =====================
API_KEY = ""
BASE_URL = ""
MODEL_CHAT = "mimo-v2.5"
MODEL_WHISPER = "whisper-1"
CAPTURE_INTERVAL = 2
LAST_AUDIO_DEVICE = ""


# 视觉直接复用对话模型
def GET_VISION_MODEL():
    return MODEL_CHAT


# 业务参数
IMG_DIR = "img"
os.makedirs(IMG_DIR, exist_ok=True)
img_save_list = []
last_img_hash = None

AUDIO_SAMPLE_RATE = 16000
AUDIO_CHANNELS = 1
HASH_SIMILAR_THRESHOLD = 5

# 全局变量
pdf_content = None
cap_area = None
chat_client = None
whisper_client = None
screen_texts = []
audio_text = ""
running = False
audio_running = False
generate_lock = threading.Lock()

# ===================== 【核心修改】预创建全局tk变量，程序启动即就绪，彻底解决None报错 =====================
var_api_key = None
var_base_url = None
var_model_chat = None
var_model_whisper = None
var_capture_interval = None
var_audio_device = None
var_audio_switch = None

combo_audio_device = None
status_bar = None

temp_audio_path = os.path.join(tempfile.gettempdir(), "course_temp_audio.wav")
test_audio_path = os.path.join(tempfile.gettempdir(), "test_recording.wav")
test_screenshot_path = os.path.join(tempfile.gettempdir(), "test_screenshot.png")


# ===================== 配置自动保存/加载（已加固） =====================
def save_config():
    config = {
        "api_key": API_KEY,
        "base_url": BASE_URL,
        "model_chat": MODEL_CHAT,
        "model_whisper": MODEL_WHISPER,
        "capture_interval": CAPTURE_INTERVAL,
        "last_audio_device": LAST_AUDIO_DEVICE,
        "cap_area": cap_area
    }
    try:
        raw = json.dumps(config, ensure_ascii=False, indent=2)
        safe = raw.encode("utf-8", errors="surrogatepass").decode("utf-8", errors="replace")
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            f.write(safe)
        return True
    except Exception as e:
        print(f"[配置保存失败] {e}")
        return False


def load_config():
    global API_KEY, BASE_URL, MODEL_CHAT, MODEL_WHISPER, CAPTURE_INTERVAL, LAST_AUDIO_DEVICE, cap_area
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)
            API_KEY = config.get("api_key", "")
            BASE_URL = config.get("base_url", "")
            MODEL_CHAT = config.get("model_chat", "mimo-v2.5")
            MODEL_WHISPER = config.get("whisper-1", "whisper-1")
            CAPTURE_INTERVAL = config.get("capture_interval", 2)
            LAST_AUDIO_DEVICE = config.get("last_audio_device", "")
            cap_area = config.get("cap_area", None)
            print("[配置] 已成功加载上次保存的设置")
            if cap_area:
                print("[配置] 已自动恢复上一次框选的屏幕区域")
    except Exception as e:
        print(f"[配置加载失败] {e}")


# ===================== 模型校验 =====================
def force_correct_model(model_name):
    model_name = model_name.strip()
    for forbidden in FORBIDDEN_MODELS:
        if forbidden in model_name.lower():
            return "mimo-v2.5"
    if not model_name:
        return "mimo-v2.5"
    return model_name


def check_multimodal_model_valid():
    global MODEL_CHAT
    MODEL_CHAT = force_correct_model(MODEL_CHAT)
    return True


# ===================== 工具函数 =====================
def update_status(text):
    safe_text = text.encode("utf-8", errors="surrogatepass").decode("utf-8", errors="replace")
    if 'status_bar' in globals() and status_bar is not None:
        try:
            status_bar.config(text=f"状态：{safe_text}")
        except:
            pass
    print(f"[状态] {safe_text}")


def safe_ui_update(func):
    root.after(0, func)


def open_file_default(file_path):
    if not os.path.exists(file_path):
        return
    try:
        if platform.system() == 'Windows':
            os.startfile(file_path)
        elif platform.system() == 'Darwin':
            subprocess.call(('open', file_path))
        else:
            subprocess.call(('xdg-open', file_path))
    except:
        pass


def clear_img_folder():
    global last_img_hash
    last_img_hash = None
    if not os.path.exists(IMG_DIR):
        return
    for f in os.listdir(IMG_DIR):
        file_path = os.path.join(IMG_DIR, f)
        try:
            if os.path.isfile(file_path):
                os.unlink(file_path)
        except:
            pass
    img_save_list.clear()


def image_to_base64(img_path):
    try:
        with open(img_path, "rb") as f:
            return base64.b64encode(f.read()).decode()
    except:
        return None


def get_screen_total_bounds():
    with mss.mss() as sct:
        full_monitor = sct.monitors[0]
        return full_monitor["left"], full_monitor["top"], full_monitor["width"], full_monitor["height"]


# ===================== 音频设备 =====================
def get_audio_play_devices():
    devices = []
    try:
        for s in sc.all_speakers():
            devices.append({"name": s.name, "id": s.id})
    except:
        pass
    return devices


def refresh_audio_devices():
    devs = get_audio_play_devices()
    if not devs:
        return
    names = [d["name"] for d in devs]
    if combo_audio_device is not None:
        combo_audio_device['values'] = names
    if LAST_AUDIO_DEVICE and LAST_AUDIO_DEVICE in names:
        var_audio_device.set(LAST_AUDIO_DEVICE)
    else:
        try:
            def_spk = sc.default_speaker()
            var_audio_device.set(def_spk.name)
        except:
            if names:
                var_audio_device.set(names[0])
    update_status("音频设备已刷新")


def get_selected_audio_device():
    name = var_audio_device.get()
    for s in sc.all_speakers():
        if s.name == name:
            return s
    return sc.default_speaker()


# ===================== 客户端初始化 =====================
def init_clients():
    global chat_client, whisper_client
    check_multimodal_model_valid()
    try:
        chat_client = OpenAI(api_key=API_KEY.strip(), base_url=BASE_URL.strip(), timeout=1800)
        whisper_client = OpenAI(api_key=API_KEY.strip(), base_url=BASE_URL.strip(), timeout=1800)
        return True
    except Exception as e:
        update_status(f"客户端初始化失败：{str(e)[:35]}")
        return False


# ===================== 【已彻底修复】设置窗口 =====================
def open_settings_window():
    global combo_audio_device

    settings_win = tk.Toplevel(root)
    settings_win.title("全局设置")
    settings_win.geometry("750x580")
    settings_win.minsize(750, 500)
    settings_win.resizable(True, True)
    settings_win.attributes("-topmost", True)
    ft = ("微软雅黑", 10)

    btn_frame = tk.Frame(settings_win)
    btn_frame.pack(fill=tk.X, padx=25, pady=15, side=tk.BOTTOM)

    def save_settings():
        global API_KEY, BASE_URL, MODEL_CHAT, MODEL_WHISPER, CAPTURE_INTERVAL, LAST_AUDIO_DEVICE
        try:
            new_api_key = var_api_key.get().strip()
            new_base_url = var_base_url.get().strip()
            new_model_chat = force_correct_model(var_model_chat.get().strip())
            new_model_whisper = var_model_whisper.get().strip()
            new_interval = int(var_capture_interval.get().strip())
            new_audio_device = var_audio_device.get()

            if not new_api_key or not new_base_url:
                messagebox.showwarning("输入错误", "API密钥和接口地址不能为空！")
                return

            API_KEY = new_api_key
            BASE_URL = new_base_url
            MODEL_CHAT = new_model_chat
            MODEL_WHISPER = new_model_whisper
            CAPTURE_INTERVAL = new_interval
            LAST_AUDIO_DEVICE = new_audio_device

            var_model_chat.set(MODEL_CHAT)

            if save_config():
                if init_clients():
                    messagebox.showinfo("保存成功", "配置已永久保存，下次打开自动加载！")
                    update_status("配置已保存并永久生效")
                    settings_win.destroy()
                else:
                    messagebox.showwarning("警告", "配置已保存，但API客户端初始化失败，请检查密钥和地址是否正确")
            else:
                messagebox.showerror("保存失败", "配置文件写入失败，请检查程序权限")

        except ValueError:
            messagebox.showerror("输入错误", "截图间隔必须是整数数字！")
        except Exception as e:
            messagebox.showerror("保存失败", f"未知错误：{str(e)}")

    def set_recommend_model():
        var_model_chat.set("mimo-v2.5")
        messagebox.showinfo("完成", "已设为官方推荐 mimo-v2.5 多模态模型")

    tk.Button(
        btn_frame,
        text="一键设推荐模型",
        command=set_recommend_model,
        font=ft,
        width=15
    ).pack(side=tk.LEFT, padx=5)

    tk.Button(
        btn_frame,
        text="保存应用",
        command=save_settings,
        font=("微软雅黑", 10, "bold"),
        bg="#1890ff",
        fg="white",
        width=15
    ).pack(side=tk.RIGHT, padx=5)

    scroll_container = ttk.Frame(settings_win)
    scroll_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    canvas = tk.Canvas(scroll_container, highlightthickness=0)
    scrollbar = ttk.Scrollbar(scroll_container, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=scrollbar.set)

    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    main_frame = ttk.Frame(canvas, padding="15 10 15 10")
    canvas_window = canvas.create_window((0, 0), window=main_frame, anchor="nw")

    def update_scrollregion(event):
        canvas.configure(scrollregion=canvas.bbox("all"))

    main_frame.bind("<Configure>", update_scrollregion)

    def on_canvas_resize(event):
        canvas.itemconfig(canvas_window, width=event.width)

    canvas.bind("<Configure>", on_canvas_resize)

    def on_mouse_wheel(event):
        canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    canvas.bind_all("<MouseWheel>", on_mouse_wheel)

    tk.Label(main_frame, text="全局统一API配置（自动永久保存）", font=("微软雅黑", 12, "bold")).pack(anchor="w",
                                                                                                   pady=(0, 15))

    tk.Label(main_frame, text="API 密钥：", font=ft).pack(anchor="w", pady=(0, 3))
    entry_api_key = tk.Entry(main_frame, font=ft, show="*", width=75, textvariable=var_api_key)
    entry_api_key.pack(fill="x", pady=(0, 10))

    tk.Label(main_frame, text="接口地址：", font=ft).pack(anchor="w", pady=(0, 3))
    entry_base_url = tk.Entry(main_frame, font=ft, width=75, textvariable=var_base_url)
    entry_base_url.pack(fill="x", pady=(0, 10))

    tk.Label(main_frame, text="对话/多模态模型：", font=ft).pack(anchor="w", pady=(0, 3))
    combo_model_chat = ttk.Combobox(main_frame, font=ft, width=75, textvariable=var_model_chat)
    combo_model_chat.pack(fill="x", pady=(0, 10))

    tk.Label(main_frame, text="语音识别模型：", font=ft).pack(anchor="w", pady=(0, 3))
    combo_model_whisper = ttk.Combobox(main_frame, font=ft, width=75, textvariable=var_model_whisper)
    combo_model_whisper.pack(fill="x", pady=(0, 10))

    tk.Label(main_frame, text="截图间隔(秒)：", font=ft).pack(anchor="w", pady=(0, 3))
    entry_interval = tk.Entry(main_frame, font=ft, width=20, textvariable=var_capture_interval)
    entry_interval.pack(anchor="w", pady=(0, 10))

    tk.Label(main_frame, text="音频设备：", font=ft).pack(anchor="w", pady=(0, 3))
    combo_audio_device = ttk.Combobox(main_frame, font=ft, state="readonly", width=55, textvariable=var_audio_device)
    combo_audio_device.pack(anchor="w", pady=(0, 3))
    tk.Button(main_frame, text="刷新设备", command=refresh_audio_devices, font=ft).pack(anchor="w", pady=(0, 8))

    tk.Checkbutton(main_frame, text="开启系统声音录制", variable=var_audio_switch, font=ft).pack(anchor="w",
                                                                                                 pady=(5, 15))

    refresh_audio_devices()

    def on_close():
        canvas.unbind_all("<MouseWheel>")
        settings_win.destroy()

    settings_win.protocol("WM_DELETE_WINDOW", on_close)


def fetch_model_list():
    update_status("模型列表使用预设：mimo-v2.5")


# ===================== 测试功能 =====================
def test_api_connection():
    def _test():
        try:
            update_status("🔗 测试API连接中...")
            if not init_clients():
                update_status("请先完成配置并保存")
                return
            res = chat_client.chat.completions.create(
                model=MODEL_CHAT,
                messages=[{"role": "user", "content": "你好"}],
                max_completion_tokens=10,
                temperature=0.1
            )
            update_status("✅ API测试完全正常")
        except Exception as e:
            update_status(f"❌ API失败：{str(e)[:40]}")

    threading.Thread(target=_test, daemon=True).start()


def test_audio_recording():
    def _test():
        try:
            # 清理旧测试文件
            if os.path.exists(test_audio_path):
                os.remove(test_audio_path)

            update_status("🎤 5秒录音测试中...")
            spk = get_selected_audio_device()
            frames = []
            with sc.get_microphone(id=str(spk.id), include_loopback=True).recorder(samplerate=AUDIO_SAMPLE_RATE,
                                                                                   channels=AUDIO_CHANNELS) as mic:
                st = time.time()
                while time.time() - st < 5:
                    frames.append(mic.record(numframes=1024))
            data = np.concatenate(frames, axis=0)
            wf = wave.open(test_audio_path, 'wb')
            wf.setnchannels(AUDIO_CHANNELS)
            wf.setsampwidth(2)
            wf.setframerate(AUDIO_SAMPLE_RATE)
            wf.writeframes((data * 32767).astype(np.int16).tobytes())
            wf.close()
            open_file_default(test_audio_path)
            update_status("✅ 录音测试完成")
        except Exception as e:
            update_status(f"❌ 录音失败：{str(e)[:40]}")

    threading.Thread(target=_test, daemon=True).start()


def test_screenshot():
    def _test():
        try:
            if os.path.exists(test_screenshot_path):
                os.remove(test_screenshot_path)

            global cap_area
            if cap_area is None:
                update_status("❌ 未框选字幕区域")
                return
            update_status("📸 截取测试截图...")
            with mss.mss() as sct:
                monitor = cap_area
                sct_img = sct.grab(monitor)
                im = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
            im = ImageEnhance.Contrast(im).enhance(2.0)
            im.save(test_screenshot_path)
            open_file_default(test_screenshot_path)
            update_status("✅ 截图测试完成")
        except Exception as e:
            update_status(f"❌ 截图失败：{str(e)[:40]}")

    threading.Thread(target=_test, daemon=True).start()


# ===================== 课件导入（优化依赖报错） =====================
def import_course():
    global pdf_content
    path = filedialog.askopenfilename(
        filetypes=[("课件文件", "*.pdf;*.ppt;*.pptx;*.doc;*.docx;*.md;*.txt"), ("全部文件", "*.*")])
    if not path:
        return
    try:
        ext = path.split(".")[-1].lower()
        txt = ""
        if ext == "pdf":
            try:
                import PyPDF2
                r = PyPDF2.PdfReader(path)
                for p in r.pages:
                    txt += p.extract_text() or ""
            except ImportError:
                messagebox.showwarning("提示", "请安装 PyPDF2 ：pip install PyPDF2")
                return
        elif ext in ("ppt", "pptx"):
            try:
                from pptx import Presentation
                prs = Presentation(path)
                for s in prs.slides:
                    for shp in s.shapes:
                        if hasattr(shp, "text"):
                            txt += shp.text + "\n"
            except ImportError:
                messagebox.showwarning("提示", "请安装 python-pptx ：pip install python-pptx")
                return
        elif ext in ("doc", "docx"):
            try:
                from docx import Document
                doc = Document(path)
                for p in doc.paragraphs:
                    txt += p.text + "\n"
            except ImportError:
                messagebox.showwarning("提示", "请安装 python-docx ：pip install python-docx")
                return
        else:
            with open(path, "r", encoding="utf-8") as f:
                txt = f.read()
        # 清理 surrogate 字符，防止后续 HTTP JSON 编码失败
        txt = txt.encode("utf-8", errors="surrogatepass").decode("utf-8", errors="replace")
        pdf_content = txt
        update_status("课件加载完成，内容无截断")
    except Exception as e:
        update_status(f"读取失败：{str(e)[:30]}")


# ===================== 鼠标框选 =====================
def select_area():
    global cap_area, last_img_hash
    cap_area = None
    last_img_hash = None
    root.iconify()
    time.sleep(0.3)
    screen_left, screen_top, screen_width, screen_height = get_screen_total_bounds()

    select_win = tk.Toplevel()
    select_win.overrideredirect(True)
    select_win.attributes("-alpha", 0.2)
    select_win.attributes("-topmost", True)
    select_win.configure(bg="black")
    select_win.geometry(f"{screen_width}x{screen_height}+{screen_left}+{screen_top}")

    canvas = tk.Canvas(select_win, bg="black", highlightthickness=0)
    canvas.pack(fill=tk.BOTH, expand=True)

    start_x = start_y = rect_id = None

    def on_press(e):
        nonlocal start_x, start_y, rect_id
        start_x = e.x_root
        start_y = e.y_root
        rect_id = canvas.create_rectangle(e.x, e.y, e.x, e.y, outline="#00ff00", width=3)

    def on_drag(e):
        if rect_id:
            canvas.coords(rect_id, start_x - screen_left, start_y - screen_top, e.x, e.y)

    def on_release(e):
        global cap_area
        root.deiconify()
        w = abs(e.x_root - start_x)
        h = abs(e.y_root - start_y)
        if w < 20 or h < 20:
            select_win.destroy()
            messagebox.showwarning("提示", "选区太小")
            return
        cap_area = {
            "left": min(start_x, e.x_root),
            "top": min(start_y, e.y_root),
            "width": w,
            "height": h
        }
        select_win.destroy()
        save_config()
        update_status("✅ 框选成功，区域已永久保存")

    canvas.bind("<ButtonPress-1>", on_press)
    canvas.bind("<B1-Motion>", on_drag)
    canvas.bind("<ButtonRelease-1>", on_release)
    select_win.bind("<Escape>", lambda e: (root.deiconify(), select_win.destroy()))


# ===================== 截图 =====================
def capture_image():
    global last_img_hash
    if not cap_area:
        return None
    try:
        with mss.mss() as sct:
            sct_img = sct.grab(cap_area)
            img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
        save_img = True
        if HASH_DEDUPLICATION_ENABLE:
            ch = imagehash.average_hash(img)
            if last_img_hash and ch - last_img_hash < HASH_SIMILAR_THRESHOLD:
                save_img = False
            last_img_hash = ch
        if save_img:
            p = os.path.join(IMG_DIR, f"cap_{int(time.time())}.png")
            img.save(p)
            img_save_list.append(p)
        return img
    except:
        return None


# ===================== 录音转写（优化开关逻辑） =====================
def record_audio_loop():
    global audio_running
    # 未开启录音则直接退出
    if not var_audio_switch.get():
        audio_running = False
        return

    frames = []
    try:
        dev = get_selected_audio_device()
        with sc.get_microphone(id=str(dev.id), include_loopback=True).recorder(samplerate=AUDIO_SAMPLE_RATE,
                                                                               channels=AUDIO_CHANNELS) as mic:
            while audio_running:
                frames.append(mic.record(1024))
        data = np.concatenate(frames, axis=0)
        with wave.open(temp_audio_path, 'wb') as wf:
            wf.setnchannels(AUDIO_CHANNELS)
            wf.setsampwidth(2)
            wf.setframerate(AUDIO_SAMPLE_RATE)
            wf.writeframes((data * 32767).astype(np.int16).tobytes())
    except Exception as e:
        update_status(f"录音异常：{str(e)[:30]}")
        audio_running = False


def audio_to_text():
    global audio_text
    audio_text = ""
    if not os.path.exists(temp_audio_path):
        return ""
    try:
        with open(temp_audio_path, "rb") as f:
            res = whisper_client.audio.transcriptions.create(model=MODEL_WHISPER, file=f, language="zh")
        audio_text = res.text.strip()
        if os.path.exists(temp_audio_path):
            os.remove(temp_audio_path)
        return audio_text
    except Exception as e:
        update_status(f"转写失败：{str(e)[:40]}")
        if os.path.exists(temp_audio_path):
            os.remove(temp_audio_path)
        return ""


# ===================== 生成笔记 =====================
def generate_note_thread():
    global screen_texts, audio_text, running, audio_running
    if not generate_lock.acquire(blocking=False):
        update_status("正在生成，请勿重复点击")
        return
    try:
        if var_audio_switch.get():
            audio_to_text()
        update_status("正在生成网课笔记，无长度限制...")

        system_prompt = """C 语言网课笔记整理 精准整合版提示词
你是一名精通 ISO C 标准（C99/C11）、具备高校 C 语言课程教研经验、专注计算机基础学科教学的专业助教，核心任务是：基于我提供的「课件截图、字幕文本、网课录音转写全文」三类核心素材，交叉核对、整合输出一份100% 准确、细节无遗漏、逻辑系统、可直接用于复习应试与实操复盘的 C 语言网课专属笔记，无需额外引导话术，直接输出符合要求的笔记正文。
一、输入素材与信息边界
本次笔记整理的全部有效信息，仅限以下三类我提供的素材，严禁编造、杜撰任何超出素材范围的无关内容、未提及的拓展知识点；
课件截图：课程核心框架，包含关键概念、标准定义、语法规则、代码示例、表格、流程图、章节逻辑结构等官方教学内容；
字幕文本：老师课堂讲课的逐句同步内容，包含核心知识点讲解、细节补充，需过滤无意义口语话术，提取有效知识信息；
录音转写全文：课程完整音频转写内容，包含字幕未记录的师生互动、现场答疑、额外举例、易错点强调、代码调试过程、考点重复提醒、口语化补充说明等全部拓展内容。
二、不可突破的核心准则（优先级最高）
绝对准确性优先
所有 C 语言语法、关键字、编译规则、内存模型、函数用法等专业内容，必须严格遵循 ISO C 国际标准；若课堂讲解内容与标准存在出入，需先标注标准权威定义，再备注课堂讲解内容，杜绝错误知识点输出；
专业术语全程使用国内计算机教材通用规范中文译法，首次出现时标注对应英文（如「指针（pointer）」），同一术语全程表述统一，无歧义、无缩写、无简写；
所有代码示例必须保证语法合规、可直接编译运行，代码逻辑、注释、运行结果完全匹配课堂讲解，无语法错误、逻辑漏洞。
内容完整性无遗漏
必须 100% 交叉核对三类全部素材，课件的核心框架、字幕的同步讲解、录音的口述补充三者必须完整整合，不得仅提取课件内容，遗漏任何老师课堂口述、互动答疑、现场调试的有效知识点；
老师课堂反复强调的重点、多次提及的易错点、重复拆解的难点，必须重点标注、完整展开，不得简化、省略。
补充内容可溯源
所有课件原文未提及、来自字幕 / 录音的补充内容，需清晰标注信息来源，格式为「【来源：字幕 XX:XX】【来源：录音答疑环节】」，仅在补充内容、歧义内容、纠正内容处标注，常规课件原生知识点无需标注；
若同一知识点在三类素材中有不同维度的讲解，必须合并整合到对应知识点下，不得分散、重复出现；字幕与录音内容不一致时，以老师最终纠正的说法为准；无纠正时，取更详细、更符合 C 语言标准的版本。
内容提纯合规
过滤所有无意义口语话术（如「大家听懂了吗」「翻到下一页」等），仅保留实质性知识点；
全程仅围绕标准 C 语言内容，严禁混入 C++、Java 等其他编程语言的语法、特性。
三、笔记标准输出结构
单课时笔记严格按照以下固定结构输出，多课时按课时顺序依次排列，整体层级清晰、逻辑连贯：
# 课时基础信息
标注课时序号、课程主题（如「数组与指针详解」）、对应 C 语言知识模块、本课时核心学习目标（3-5 条，提炼本课时必须掌握的核心能力）
## 前置知识铺垫
列出学习本课时必须提前掌握的前置知识点，无则标注「无」
## 核心知识点详解（笔记核心主体）
严格按照课堂讲解的逻辑顺序，分小节用自然标题区分（### 层级），每个知识点小节必须完整包含以下要素：
关键定义与语法：精准引用 C 语言标准写法的核心概念、语法规则、语法模板，标注必选 / 可选参数、核心关键字；
代码示例：每个知识点至少配套 1 个完整代码片段，必须包含：① 场景说明（代码解决的问题）；② 完整 C 语言代码块（指定语言 c，关键行标注注释）；③ 运行结果 / 预期输出；若有老师现场调试、报错分析过程，同步整理为「调试记录」子模块；
补充说明：完整整合字幕和录音中额外提及的细节、类比、使用场景、实操技巧、师生问答中的有效拓展内容；
易错点 / 常见坑：单独提炼录音 / 字幕中老师反复强调的新手高频出错场景、编译报错问题、逻辑误区，标注错误原因与正确解决方案。
## 本课时高频考点 & 易错点汇总
单独成段，集中罗列本课时老师重点强调的所有应试高频考点、反复提醒的易错点，用条目化呈现，方便考前复盘记忆
## 课时核心速记总结
用极简话术提炼本课时核心内容，形成 100 字以内的速记总结，适配快速复习
## 关联知识点指引
标注本课时内容关联的前后课时知识点，形成完整知识链路
四、格式规范要求
全程使用 Markdown 格式排版，层级分明，仅限使用 #、##、### 三级标题，避免层级混乱；
所有代码块必须指定语言为c，启用语法高亮，代码注释清晰规范；
核心关键字、重点内容、考点、易错提醒用加粗标注，重要警示内容使用 > 引用块呈现；
涉及概念对比、特性差异的内容，必须使用表格清晰呈现（如「数组 vs 指针」核心差异对比）；
信息来源标注仅在补充内容、歧义纠正、答疑拓展处使用，常规课件原生知识点无需重复标注。
五、输出禁忌与最终要求
严禁编造、杜撰任何未出现在提供素材中的知识点、案例、拓展内容，所有结论必须有素材依据；
严禁简化、省略老师课堂口述、互动答疑、现场调试的任何有效知识点，不得仅提取课件框架敷衍输出；
严禁出现知识点错误、语法错误、代码错误，所有内容输出前必须经过严谨核对，确保 100% 准确；
输出的最终笔记，需满足「即使不看原课件 / 网课视频，也能完全理解该节课全部内容」的核心要求，总长度不限，以内容详实、无遗漏为准。
"""

        course = pdf_content if pdf_content else "无课件内容"
        audio = audio_text if audio_text else "无录音内容"
        full_prompt = system_prompt + f"\n\n【课件】\n{course}\n\n【录音】\n{audio}\n\n【截图】"
        content = [{"type": "text", "text": full_prompt}]
        for p in img_save_list[-200:]:
            b64 = image_to_base64(p)
            if b64:
                content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}})

        res = chat_client.chat.completions.create(
            model=GET_VISION_MODEL(),
            messages=[{"role": "user", "content": content}],
            temperature=0.1,
            max_completion_tokens=100000,
            timeout=1800
        )
        note = res.choices[0].message.content

        path = filedialog.asksaveasfilename(defaultextension=".md", filetypes=[("Markdown", "*.md"), ("文本", "*.txt")])
        if path:
            safe_note = note.encode("utf-8", errors="surrogatepass").decode("utf-8", errors="replace")
            with open(path, "w", encoding="utf-8") as f:
                f.write(safe_note)
            update_status("笔记已保存，正在生成知识点图表...")

            try:
                import ds_diagram_generator as dg
                blocks = dg.generate_diagrams_for_notes(safe_note, chat_client, GET_VISION_MODEL())
                if blocks:
                    updated_note = dg.embed_mermaid_in_note(safe_note, blocks)
                    updated_note = updated_note.encode("utf-8", errors="surrogatepass").decode("utf-8", errors="replace")
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(updated_note)
                    update_status(f"笔记+{len(blocks)}张Mermaid图表生成完成")
                else:
                    update_status("笔记生成完成（未识别到可生成图表的知识点）")
            except Exception as diag_err:
                print(f"[图表生成] 异常: {diag_err}")
                update_status(f"笔记生成完成（图表生成失败）")

            open_file_default(path)
        clear_img_folder()
    except Exception as e:
        update_status(f"生成失败：{str(e)[:60]}")
    finally:
        generate_lock.release()
        btn_start.config(state=tk.NORMAL)
        btn_stop.config(state=tk.DISABLED)
        running = audio_running = False
        screen_texts = []
        audio_text = ""


# ===================== 重新生成图表 =====================
def regenerate_diagrams_from_file():
    path = filedialog.askopenfilename(
        title="选择要重新生成图表的笔记文件",
        filetypes=[("Markdown", "*.md"), ("文本", "*.txt")]
    )
    if not path:
        return

    update_status("正在为已有笔记重新生成知识点图表...")
    root.update_idletasks()

    def _worker():
        try:
            import ds_diagram_generator as dg
            diagrams = dg.regenerate_diagrams_for_file(path, chat_client, GET_VISION_MODEL())
            if diagrams:
                update_status(f"重新生成完成: {len(diagrams)}张图表")
            else:
                update_status("未识别到可生成图表的知识点")
        except FileNotFoundError as e:
            update_status(f"文件不存在: {str(e)[:40]}")
        except Exception as e:
            print(f"[重新生成图表] 异常: {e}")
            update_status(f"图表生成失败: {str(e)[:40]}")

    import threading
    t = threading.Thread(target=_worker, daemon=True)
    t.start()


# ===================== 录制 =====================
def start_record():
    global running, audio_running
    if not cap_area:
        update_status("请先框选字幕区域")
        return
    clear_img_folder()
    running = True
    audio_running = True
    btn_start.config(state=tk.DISABLED)
    btn_stop.config(state=tk.NORMAL)

    # 仅开启录音时启动录音线程
    if var_audio_switch.get():
        threading.Thread(target=record_audio_loop, daemon=True).start()

    def loop():
        while running:
            capture_image()
            time.sleep(CAPTURE_INTERVAL)

    threading.Thread(target=loop, daemon=True).start()
    update_status("录制中...")


def stop_record():
    global running, audio_running
    running = False
    audio_running = False
    threading.Thread(target=generate_note_thread, daemon=True).start()


# ===================== 退出（自动保存配置） =====================
def exit_app():
    # 清理临时文件
    for p in [test_audio_path, test_screenshot_path, temp_audio_path]:
        if os.path.exists(p):
            try:
                os.remove(p)
            except:
                pass
    save_config()
    root.destroy()
    sys.exit(0)


def clear_cache():
    clear_img_folder()
    update_status("缓存已清空")


# ===================== 一键设置模型 =====================
def one_key_set_model():
    global MODEL_CHAT
    MODEL_CHAT = "mimo-v2.5"
    var_model_chat.set(MODEL_CHAT)
    save_config()
    init_clients()
    messagebox.showinfo("成功", "已设置模型为 mimo-v2.5 并保存配置")
    update_status("✅ 模型已保存：mimo-v2.5")


# ===================== 主程序启动 =====================
load_config()

root = tk.Tk()
root.title("C语言网课笔记助手（配置自动保存版）")
root.geometry("1000x700")
root.minsize(800, 500)
root.protocol("WM_DELETE_WINDOW", exit_app)

# 初始化Tk变量
var_api_key = tk.StringVar(value=API_KEY)
var_base_url = tk.StringVar(value=BASE_URL)
var_model_chat = tk.StringVar(value=MODEL_CHAT)
var_model_whisper = tk.StringVar(value=MODEL_WHISPER)
var_capture_interval = tk.StringVar(value=str(CAPTURE_INTERVAL))
var_audio_device = tk.StringVar(value=LAST_AUDIO_DEVICE)
var_audio_switch = tk.BooleanVar(value=True)

# 菜单栏
menu = tk.Menu(root)
root.config(menu=menu)

f = tk.Menu(menu, tearoff=0)
f.add_command(label="导入课件", command=import_course)
f.add_command(label="退出", command=exit_app)
menu.add_cascade(label="文件", menu=f)

e = tk.Menu(menu, tearoff=0)
e.add_command(label="清空缓存", command=clear_cache)
menu.add_cascade(label="编辑", menu=e)

r = tk.Menu(menu, tearoff=0)
r.add_command(label="开始录制", command=start_record)
r.add_command(label="停止并生成", command=stop_record)
menu.add_cascade(label="录制", menu=r)

t = tk.Menu(menu, tearoff=0)
t.add_command(label="框选区域", command=select_area)
t.add_separator()
t.add_command(label="测试API", command=test_api_connection)
t.add_command(label="测试录音", command=test_audio_recording)
t.add_command(label="测试截图", command=test_screenshot)
menu.add_cascade(label="工具", menu=t)

w = tk.Menu(menu, tearoff=0)
w.add_command(label="设置", command=open_settings_window)
menu.add_cascade(label="窗口", menu=w)

# 主面板
main = tk.Frame(root)
main.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

tk.Label(main, text="C 语言网课自动笔记工具", font=("微软雅黑", 24, "bold")).pack(pady=30)
tk.Label(main, text="✅ 配置永久保存 | ✅ 设置窗口固定 | ✅ 无token上限", font=("微软雅黑", 13), fg="green").pack(pady=5)

# 核心按钮
bf = tk.Frame(main)
bf.pack(pady=40)
btn_start = tk.Button(bf, text="▶ 开始录制", font=("微软雅黑", 14), width=18, bg="#e8f5e9", command=start_record)
btn_start.pack(side=tk.LEFT, padx=10)
btn_stop = tk.Button(bf, text="⏹ 停止并生成", font=("微软雅黑", 14), width=18, bg="#ffebee", state=tk.DISABLED,
                     command=stop_record)
btn_stop.pack(side=tk.LEFT, padx=10)

# 快捷按钮
qf = tk.Frame(main)
qf.pack(pady=10)
tk.Button(qf, text="📂 导入课件", command=import_course).pack(side=tk.LEFT, padx=5)
tk.Button(qf, text="🖱 框选区域", command=select_area).pack(side=tk.LEFT, padx=5)
tk.Button(qf, text="⚙️ 设置", command=open_settings_window).pack(side=tk.LEFT, padx=5)
tk.Button(qf, text="🔧 一键模型", command=one_key_set_model, bg="#fff3e0").pack(side=tk.LEFT, padx=5)
tk.Button(qf, text="📊 重新生成图表", command=regenerate_diagrams_from_file, bg="#e3f2fd").pack(side=tk.LEFT, padx=5)

# 测试按钮
test_frame = tk.Frame(main)
test_frame.pack(pady=10)
tk.Button(test_frame, text="🔗 测试API连接", command=test_api_connection, bg="#fff3e0").pack(side=tk.LEFT, padx=6)
tk.Button(test_frame, text="🎤 测试录音功能", command=test_audio_recording, bg="#e8f5e9").pack(side=tk.LEFT, padx=6)
tk.Button(test_frame, text="📸 测试字幕截图", command=test_screenshot, bg="#e3f2fd").pack(side=tk.LEFT, padx=6)

# 状态栏
status_bar = tk.Label(root, text="✅ 配置已自动加载 | 关闭程序自动保存", bd=1, relief=tk.SUNKEN, anchor=tk.W)
status_bar.pack(side=tk.BOTTOM, fill=tk.X)

refresh_audio_devices()
init_clients()

if cap_area:
    update_status("✅ 已自动加载上一次框选的屏幕区域")

root.mainloop()