import os
import shutil
import subprocess


def start_terminal(cwd):
    terminals = [
        "x-terminal-emulator",
        "ptyxis",
        "gnome-terminal",
        "konsole",
        "xfce4-terminal",
        "alacritty",
        "kitty",
        "foot",
        "xterm",
    ]


    env_term = os.environ.get("TERMINAL")
    if env_term:
        terminals.insert(0, env_term)

    for term in terminals:
        if shutil.which(term):
            subprocess.Popen(
                [term],
                cwd=os.path.expanduser(cwd),
                start_new_session=True,
                
            )
            break
    else:
        raise RuntimeError("Terminal isn't installed")
