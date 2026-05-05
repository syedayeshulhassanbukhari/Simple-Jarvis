import json
import os

from actions import handle_action, is_exit_command
from llm_ollama import OllamaClient
from stt_vosk import VoskSTT
from tts_pyttsx3 import LocalTTS

DEFAULT_CONFIG_FILES = ["config.json", "config.example.json"]


def load_config():
    for path in DEFAULT_CONFIG_FILES:
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as handle:
                return json.load(handle)
    raise FileNotFoundError("Missing config.json or config.example.json")


def main():
    try:
        cfg = load_config()
    except Exception as exc:
        print(f"Config error: {exc}")
        return 1

    ollama_url = cfg.get("ollama_url", "http://localhost:11434")
    model = cfg.get("ollama_model", "llama3.2:3b")
    system_prompt = cfg.get("system_prompt", "You are a helpful local assistant.")
    vosk_path = cfg.get("vosk_model_path", "")
    sample_rate = int(cfg.get("sample_rate", 16000))
    stt = VoskSTT(vosk_path, sample_rate=sample_rate)
    llm = OllamaClient(ollama_url, model, system_prompt=system_prompt)
    enable_tts = bool(cfg.get("enable_tts", True))
    tts_voice = cfg.get("tts_voice") or None
    tts_rate = cfg.get("tts_rate")
    tts = LocalTTS(enabled=enable_tts, voice_name=tts_voice, rate=tts_rate)

    print("Jarvis local assistant ready.")
    print("Press Enter to speak, or type a command. Type 'q' to quit.")

    while True:
        typed = input("> ").strip()
        if typed:
            if is_exit_command(typed):
                break
            text = typed
        else:
            try:
                text = stt.listen()
            except Exception as exc:
                print(f"STT error: {exc}")
                continue

        if not text:
            continue

        if is_exit_command(text):
            break

        handled, reply = handle_action(text, cfg)
        if handled:
            print(reply)
            tts.speak(reply)
            continue

        try:
            response = llm.chat(text)
        except Exception as exc:
            print(f"LLM error: {exc}")
            continue

        if response:
            print(response)
            tts.speak(response)

    print("Goodbye.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
