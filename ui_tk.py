import array
import json
import math
import os
import queue
import re
import threading
import time
import tkinter as tk

import sounddevice as sd
from vosk import KaldiRecognizer, Model

from actions import handle_action, is_exit_command
from llm_ollama import OllamaClient
from tts_pyttsx3 import LocalTTS

DEFAULT_CONFIG_FILES = ["config.json", "config.example.json"]


def load_config():
    for path in DEFAULT_CONFIG_FILES:
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as handle:
                return json.load(handle)
    raise FileNotFoundError("Missing config.json or config.example.json")


class JarvisUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Jarvis Assistant")
        self.root.geometry("900x600")
        self.root.minsize(720, 500)
        self.root.configure(bg="#0b0b0b")

        self.bg = "#0b0b0b"
        self.panel = "#111111"
        self.fg = "#f2f2f2"
        self.muted = "#9a9a9a"
        self.border = "#2a2a2a"
        self.accent = "#ffffff"

        cfg = load_config()
        self.cfg = cfg
        self.llm = OllamaClient(
            cfg.get("ollama_url", "http://localhost:11434"),
            cfg.get("ollama_model", "llama3.2:3b"),
            system_prompt=cfg.get("system_prompt", "You are a helpful local assistant."),
        )
        self.sample_rate = int(cfg.get("sample_rate", 16000))
        self.input_device = cfg.get("input_device")
        self.tts = LocalTTS(
            enabled=bool(cfg.get("enable_tts", True)),
            voice_name=cfg.get("tts_voice") or None,
            rate=cfg.get("tts_rate"),
        )

        self.busy = False
        self.status_var = tk.StringVar(value="Ready")
        self.animation_mode = "idle"
        self.pulse_job = None
        self.canvas_size = 360
        self.outer_base = 140
        self.mid_base = 108
        self.inner_base = 78
        self.core_base = 10
        self.audio_level = 0.0
        self.wave_bars = []
        self.listener_thread = None
        self.stop_event = threading.Event()
        self.listening_active = False

        self._build_ui()

    def _build_ui(self):
        center = tk.Frame(self.root, bg=self.bg)
        center.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(
            center,
            width=self.canvas_size,
            height=self.canvas_size,
            bg=self.bg,
            highlightthickness=0,
        )
        self.canvas.pack(expand=True)

        self.outer_ring = self.canvas.create_oval(0, 0, 0, 0, outline=self.muted, width=2)
        self.mid_ring = self.canvas.create_oval(0, 0, 0, 0, outline=self.border, width=1)
        self.inner_ring = self.canvas.create_oval(0, 0, 0, 0, outline=self.muted, width=2)
        self.arc_one = self.canvas.create_arc(0, 0, 0, 0, start=0, extent=90, style="arc")
        self.arc_two = self.canvas.create_arc(0, 0, 0, 0, start=180, extent=60, style="arc")
        self.core_id = self.canvas.create_oval(0, 0, 0, 0, fill=self.fg, outline="")
        self.title_id = self.canvas.create_text(
            self.canvas_size // 2,
            self.canvas_size // 2 - 10,
            text="JARVIS",
            fill=self.fg,
            font=("Bahnschrift", 28, "bold"),
        )
        self.status_id = self.canvas.create_text(
            self.canvas_size // 2,
            self.canvas_size // 2 + 24,
            text="READY",
            fill=self.muted,
            font=("Bahnschrift", 10),
        )

        self._build_waveform()
        self._set_idle_animation()
        self._build_controls()
        self._set_status("Press Start")

    def _build_controls(self):
        controls = tk.Frame(self.root, bg=self.bg, padx=16, pady=18)
        controls.pack(fill=tk.X)

        self.start_button = tk.Button(
            controls,
            text="Start",
            command=self._toggle_listening,
            bg=self.bg,
            fg=self.fg,
            activebackground=self.panel,
            activeforeground=self.fg,
            font=("Bahnschrift", 10),
            relief="solid",
            borderwidth=1,
            highlightthickness=0,
        )
        self.start_button.pack()

    def _set_circle(self, item_id, radius):
        center = self.canvas_size // 2
        self.canvas.coords(
            item_id,
            center - radius,
            center - radius,
            center + radius,
            center + radius,
        )

    def _set_idle_animation(self):
        self._set_circle(self.outer_ring, self.outer_base)
        self._set_circle(self.mid_ring, self.mid_base)
        self._set_circle(self.inner_ring, self.inner_base)
        self._set_circle(self.core_id, self.core_base)
        self.canvas.itemconfig(self.outer_ring, outline=self.muted, width=2)
        self.canvas.itemconfig(self.mid_ring, outline=self.border, width=1)
        self.canvas.itemconfig(self.inner_ring, outline=self.muted, width=2)
        self.canvas.itemconfig(self.core_id, fill=self.fg, outline="")
        self.canvas.itemconfig(self.arc_one, state="hidden")
        self.canvas.itemconfig(self.arc_two, state="hidden")
        label = self.status_var.get().upper() if self.status_var.get() else ""
        self.canvas.itemconfig(self.status_id, text=label)
        self._render_waveform(0.08)

    def _build_waveform(self):
        count = 11
        width = 6
        gap = 6
        total_width = count * width + (count - 1) * gap
        start_x = (self.canvas_size - total_width) // 2
        center_y = self.canvas_size // 2 + 86
        self.wave_bars.clear()

        for i in range(count):
            x0 = start_x + i * (width + gap)
            rect = self.canvas.create_rectangle(
                x0,
                center_y,
                x0 + width,
                center_y,
                fill=self.muted,
                outline="",
            )
            self.wave_bars.append(rect)

    def _render_waveform(self, level):
        weights = [0.2, 0.35, 0.5, 0.75, 1.0, 0.75, 0.5, 0.35, 0.2, 0.15, 0.1]
        level = max(0.02, min(level, 1.0))
        center_y = self.canvas_size // 2 + 86
        for idx, rect in enumerate(self.wave_bars):
            height = 6 + 48 * level * weights[idx]
            x0, _, x1, _ = self.canvas.coords(rect)
            self.canvas.coords(
                rect,
                x0,
                center_y - height / 2,
                x1,
                center_y + height / 2,
            )

    def _animate_pulse(self):
        if self.animation_mode == "idle":
            self._set_idle_animation()
            self.pulse_job = None
            return

        now = time.time()

        if self.animation_mode == "listening":
            audio_boost = 20 * self.audio_level
            ring_radius = self.outer_base + audio_boost + 4 * math.sin(now * 3.4)
            mid_radius = self.mid_base + audio_boost * 0.6 + 3 * math.sin(now * 3.0)
            inner_radius = self.inner_base + audio_boost * 0.4 + 2 * math.sin(now * 4.1)
            core_radius = self.core_base + 3 * self.audio_level
            shade = int(150 + 80 * (0.5 + 0.5 * math.sin(now * 3.4)))
            arc_state = "hidden"
            arc_start = 0
        else:
            ring_radius = self.outer_base + 4 * (0.5 + 0.5 * math.sin(now * 2.2))
            mid_radius = self.mid_base + 3 * (0.5 + 0.5 * math.sin(now * 2.0))
            inner_radius = self.inner_base + 2 * (0.5 + 0.5 * math.sin(now * 2.6))
            core_radius = self.core_base + 2 * (0.5 + 0.5 * math.sin(now * 3.0))
            shade = int(180 + 60 * (0.5 + 0.5 * math.sin(now * 1.8)))
            arc_state = "normal"
            arc_start = (now * 70) % 360

        color = f"#{shade:02x}{shade:02x}{shade:02x}"

        self._set_circle(self.outer_ring, ring_radius)
        self._set_circle(self.mid_ring, mid_radius)
        self._set_circle(self.inner_ring, inner_radius)
        self._set_circle(self.core_id, core_radius)
        self.canvas.itemconfig(self.outer_ring, outline=color, width=2)
        self.canvas.itemconfig(self.inner_ring, outline=color, width=2)
        self.canvas.itemconfig(self.arc_one, state=arc_state, outline=color, width=2)
        self.canvas.itemconfig(self.arc_two, state=arc_state, outline=color, width=1)
        self.canvas.itemconfig(self.arc_one, start=arc_start)
        self.canvas.itemconfig(self.arc_two, start=(arc_start + 180) % 360)
        self.canvas.coords(
            self.arc_one,
            self.canvas_size // 2 - ring_radius,
            self.canvas_size // 2 - ring_radius,
            self.canvas_size // 2 + ring_radius,
            self.canvas_size // 2 + ring_radius,
        )
        self.canvas.coords(
            self.arc_two,
            self.canvas_size // 2 - (ring_radius - 8),
            self.canvas_size // 2 - (ring_radius - 8),
            self.canvas_size // 2 + (ring_radius - 8),
            self.canvas_size // 2 + (ring_radius - 8),
        )

        if self.animation_mode == "listening":
            self._render_waveform(self.audio_level)
        elif self.animation_mode == "thinking":
            self._render_waveform(0.25)
        else:
            self._render_waveform(0.08)

        self.pulse_job = self.root.after(33, self._animate_pulse)

    def _start_listen_animation(self):
        self._start_animation("listening")

    def _stop_listen_animation(self):
        self._stop_animation("listening")

    def _start_think_animation(self):
        self._start_animation("thinking")

    def _stop_think_animation(self):
        self._stop_animation("thinking")

    def _start_animation(self, mode):
        if self.animation_mode == mode:
            return
        self.animation_mode = mode
        if not self.pulse_job:
            self._animate_pulse()

    def _stop_animation(self, mode):
        if self.animation_mode != mode:
            return
        self.animation_mode = "idle"
        if not self.pulse_job:
            self._set_idle_animation()

    def _set_status(self, text):
        self.status_var.set(text)
        label = text.upper() if text else ""
        self.canvas.itemconfig(self.status_id, text=label)

    def _safe_status(self, text):
        self.root.after(0, self._set_status, text)

    def _run_async(self, action):
        if self.busy:
            return
        self.busy = True

        def wrapper():
            try:
                action()
            finally:
                self.busy = False
                self._safe_status("Ready")

        thread = threading.Thread(target=wrapper, daemon=True)
        thread.start()

    def _normalize_text(self, text):
        cleaned = re.sub(r"[^a-z0-9\s]", "", text.lower())
        return re.sub(r"\s+", " ", cleaned).strip()

    def _toggle_listening(self):
        if self.listening_active:
            self._stop_audio_listener()
        else:
            self._start_audio_listener()

    def _set_listening_ui(self, active):
        if active:
            self.start_button.configure(text="Stop")
            self._safe_status("Listening...")
            self.root.after(0, self._start_listen_animation)
        else:
            self.start_button.configure(text="Start")
            self._safe_status("Press Start")
            self.root.after(0, self._stop_listen_animation)

    def _voice_to_command(self, text):
        command = text
        command = re.sub(r"\b([a-z]) drive\b", r"\1:\\", command)
        command = re.sub(r"\b([a-z]) colon\b", r"\1:\\", command)
        command = re.sub(r"\bbackslash\b", "\\", command)
        command = re.sub(r"\bslash\b", "\\", command)
        command = re.sub(r"\s*\\\s*", "\\", command)
        return command

    def _start_audio_listener(self):
        if self.listener_thread and self.listener_thread.is_alive():
            return
        self.stop_event.clear()
        self.listening_active = True
        self._set_listening_ui(True)
        self.listener_thread = threading.Thread(target=self._listen_loop, daemon=True)
        self.listener_thread.start()

    def _stop_audio_listener(self):
        self.stop_event.set()
        self.listening_active = False
        self._set_listening_ui(False)

    def _listen_loop(self):
        model_path = self.cfg.get("vosk_model_path", "")
        sample_rate = self.sample_rate
        if not model_path or not os.path.isdir(model_path):
            self._safe_status("Vosk model not found")
            return

        model = Model(model_path)
        recognizer = KaldiRecognizer(model, sample_rate)
        audio_queue = queue.Queue()
        device = None
        if self.input_device is not None:
            try:
                device = int(self.input_device)
            except (TypeError, ValueError):
                device = None

        def callback(indata, _frames, _time_info, status):
            if self.stop_event.is_set():
                return
            if status:
                self._safe_status(f"Mic: {status}")
            audio_queue.put(bytes(indata))
            try:
                samples = array.array("h", indata)
                if samples:
                    rms = math.sqrt(sum(x * x for x in samples) / len(samples))
                    level = min(1.0, (rms / 32768.0) * 4.0)
                    self.audio_level = 0.6 * self.audio_level + 0.4 * level
            except Exception:
                pass

        try:
            device_info = sd.query_devices(device, "input") if device is not None else None
        except Exception:
            device_info = None

        with sd.RawInputStream(
            samplerate=sample_rate,
            blocksize=8000,
            dtype="int16",
            channels=1,
            callback=callback,
            device=device,
        ):
            if device_info:
                self._safe_status(f"Mic: {device_info['name']}")
            else:
                self._safe_status("Listening...")
            while not self.stop_event.is_set():
                try:
                    data = audio_queue.get(timeout=0.2)
                except queue.Empty:
                    if self.stop_event.is_set():
                        break
                    continue

                if recognizer.AcceptWaveform(data):
                    result = json.loads(recognizer.Result())
                    text = result.get("text", "").strip()
                    if not text:
                        continue

                    normalized = self._normalize_text(text)
                    command_text = self._voice_to_command(normalized)
                    self._run_async(lambda: self._process_text(command_text, source="mic"))

        self.listening_active = False
        self._set_listening_ui(False)

    def _process_text(self, text, source="keyboard"):
        if is_exit_command(text):
            self._safe_status("Exit requested")
            return

        handled, reply = handle_action(text, self.cfg)
        if handled:
            self._safe_status(reply)
            self.tts.speak(reply)
            return

        self._safe_status("Thinking...")
        self.root.after(0, self._start_think_animation)
        try:
            response = self.llm.chat(text)
        except Exception as exc:
            self._safe_status(f"LLM error: {exc}")
            return
        finally:
            self.root.after(0, self._stop_think_animation)

        if response:
            self._safe_status("Speaking...")
            self.tts.speak(response)
            self._safe_status("Ready")


def main():
    root = tk.Tk()
    app = JarvisUI(root)
    root.mainloop()


if __name__ == "__main__":
    raise SystemExit(main())
