import requests


class OllamaClient:
    def __init__(self, base_url, model, system_prompt=""):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.system_prompt = system_prompt

    def chat(self, user_text):
        messages = []
        if self.system_prompt:
            messages.append({"role": "system", "content": self.system_prompt})
        messages.append({"role": "user", "content": user_text})

        payload = {"model": self.model, "messages": messages, "stream": False}
        response = requests.post(
            f"{self.base_url}/api/chat", json=payload, timeout=60
        )
        response.raise_for_status()
        data = response.json()
        message = data.get("message", {})
        return (message.get("content") or "").strip()
