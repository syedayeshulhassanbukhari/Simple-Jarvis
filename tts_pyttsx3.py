import pyttsx3


class LocalTTS:
    def __init__(self, enabled=True, voice_name=None, rate=None):
        self.enabled = enabled
        self.engine = None

        if enabled:
            self.engine = pyttsx3.init()
            if voice_name:
                self._set_voice_by_name(voice_name)
            if rate:
                self.engine.setProperty("rate", int(rate))

    def _set_voice_by_name(self, voice_name):
        for voice in self.engine.getProperty("voices"):
            if voice_name.lower() in voice.name.lower():
                self.engine.setProperty("voice", voice.id)
                return True
        return False

    def speak(self, text):
        if not self.enabled or not text:
            return
        self.engine.say(text)
        self.engine.runAndWait()
