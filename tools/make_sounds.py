"""Sinh hiệu ứng âm thanh WAV cho game (sóng sin + bao hình, chỉ dùng thư viện chuẩn).
Chạy: python tools/make_sounds.py  -> ghi vào src/gui/assets/sounds/. Các file WAV được commit nên chỉ cần chạy lại khi muốn đổi âm."""
import math
import struct
import wave
from pathlib import Path

RATE = 22050
OUT = Path(__file__).resolve().parent.parent / "src" / "gui" / "assets" / "sounds"


def tone(freq: float, ms: int, amp: float = 0.5, end_freq: float | None = None, decay: float = 5.0) -> list[float]:
    """Một nốt: tần số trượt từ freq tới end_freq, tắt dần theo hàm mũ, vào nhanh 4ms để không bị 'cạch'."""
    n = RATE * ms // 1000
    out, phase = [], 0.0
    for i in range(n):
        t = i / n
        f = freq + ((end_freq - freq) * t if end_freq else 0.0)
        phase += 2 * math.pi * f / RATE
        env = math.exp(-decay * t) * min(1.0, i / (RATE * 0.004))
        out.append(amp * env * math.sin(phase))
    return out


def mix(*parts: list[float]) -> list[float]:
    n = max(map(len, parts))
    return [sum(p[i] for p in parts if i < len(p)) for i in range(n)]


SOUNDS = {
    "select": tone(660, 60, 0.45, decay=6),
    "flip": mix(tone(420, 140, 0.45, 860, decay=4), tone(2200, 12, 0.2, decay=8)),
    "reject": mix(tone(196, 240, 0.4, decay=3.5), tone(185, 240, 0.4, decay=3.5)),  # hai nốt lệch nhau: nghe như "không đúng"
    "hint": tone(784, 110, 0.4, decay=4) + tone(1175, 220, 0.4, decay=3.5),
    "solved": sum((tone(f, 130 if f < 1000 else 520, 0.4, decay=3.5) for f in (523, 659, 784, 1047)), []),
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, samples in SOUNDS.items():
        with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 32767)) for s in samples))
        print(name, f"{len(samples) / RATE * 1000:.0f} ms")


if __name__ == "__main__":
    main()
