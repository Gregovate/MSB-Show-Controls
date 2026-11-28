"""Install just the entrance season-total automation from the tracked HA configuration."""
import argparse
from datetime import datetime
from pathlib import Path
import re
import shutil
import tempfile


def rule(text):
    # Locate the stable HA automation ID; leave every other rule byte-for-byte intact.
    pattern = r"""(?m)^- id: ['"]?1732222198432['"]?[ \t]*\r?$"""
    starts = list(re.finditer(pattern, text))
    if len(starts) != 1:
        raise ValueError("Expected exactly one Reset Enter Show Total automation by ID.")
    start = starts[0].start()
    next_item = re.search(r"(?m)^-(?:[ \t]|\r?$)", text[starts[0].end():])
    end = starts[0].end() + next_item.start() if next_item else len(text)
    return start, end


def install(target):
    source = Path(__file__).resolve().parents[1] / "ha" / "automations.yaml"
    repo_text = source.read_text(encoding="utf-8")
    a, b = rule(repo_text)
    replacement = repo_text[a:b].rstrip("\n") + "\n"
    original = target.read_bytes()
    live = original.decode("utf-8-sig")
    a, b = rule(live)
    newline = "\r\n" if "\r\n" in live else "\n"
    updated = live[:a] + replacement.replace("\n", newline) + live[b:]
    if updated == live:
        print("The installed automation already matches the repository.")
        return
    backup = target.with_name(target.name + "." + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".bak")
    shutil.copy2(target, backup)
    encoding = "utf-8-sig" if original.startswith(b"\xef\xbb\xbf") else "utf-8"
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
        pending = Path(tmp.name)
    try:
        pending.write_bytes(updated.encode(encoding))
        shutil.copymode(target, pending)
        if target.read_bytes() != original:
            raise RuntimeError("The live file changed during installation. Retry from the current file.")
        pending.replace(target)
    finally:
        pending.unlink(missing_ok=True)
    print(f"Installed one automation. Backup: {backup}. Reload automations in Home Assistant.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="Path to the installed automations.yaml")
    install(parser.parse_args().target)
