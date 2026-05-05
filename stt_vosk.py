import json
import os
import queue
import sys
import time

import sounddevice as sd
from vosk import KaldiRecognizer, Model


class VoskSTT:
    def __init__(self, model_path, sample_rate=16000):
        if not model_path:
            raise ValueError("vosk_model_path is required")
        if not os.path.isdir(model_path):
            raise FileNotFoundError(f"Vosk model folder not found: {model_path}")

        self.model = Model(model_path)
        self.sample_rate = sample_rate

    def listen(self, timeout_sec=15):
        audio_queue = queue.Queue()

        def callback(indata, frames, time_info, status):
            if status:
                print(status, file=sys.stderr)
            audio_queue.put(bytes(indata))

        with sd.RawInputStream(
            samplerate=self.sample_rate,
            blocksize=8000,
            dtype="int16",
            channels=1,
            callback=callback,
        ):
            recognizer = KaldiRecognizer(self.model, self.sample_rate)
            start_time = time.time()

            while True:
                if timeout_sec and (time.time() - start_time) > timeout_sec:
                    return ""

                data = audio_queue.get()
                if recognizer.AcceptWaveform(data):
                    result = json.loads(recognizer.Result())
                    return result.get("text", "").strip()
