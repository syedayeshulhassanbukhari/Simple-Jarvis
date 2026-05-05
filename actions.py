import subprocess

EXIT_PHRASES = {"q", "quit", "exit", "goodbye", "stop"}


def is_exit_command(text):
    return text.strip().lower() in EXIT_PHRASES


def open_word():
    subprocess.Popen(["cmd", "/c", "start", "", "winword"], shell=False)


def open_explorer():
    subprocess.Popen(["cmd", "/c", "start", "", "explorer"], shell=False)


def handle_action(text):
    lowered = text.lower()

    if "open word" in lowered or "start word" in lowered or "launch word" in lowered:
        open_word()
        return True, "Opening Word."

    if (
        "open file manager" in lowered
        or "open file explorer" in lowered
        or "open explorer" in lowered
    ):
        open_explorer()
        return True, "Opening File Explorer."

    return False, ""
