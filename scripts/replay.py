from __future__ import annotations
import argparse
import csv
import os
import sys
import time
from datetime import datetime
from typing import List, Dict, Any, Optional
def load_frames(csv_path: str) -> List[Dict[str, Any]]:
    frames: List[Dict[str, Any]] = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                t = datetime.fromisoformat(row.get("time", ""))
            except Exception:
                continue  # continue statement
            frame: Dict[str, Any] = {"time": t}
            try:
                frame["price"] = float(row.get("price", 0.0))
            except Exception:
                frame["price"] = 0.0
            actors: Dict[str, Dict[str, float]] = {}
            for k, v in row.items():
                if k in ("time", "price"):
                    continue  # continue statement
                if ":" in k:
                    name, field = k.split(":", 1)
                    actors.setdefault(name, {})
                    try:
                        actors[name][field] = float(v) if v not in ("", None) else 0.0
                    except Exception:
                        actors[name][field] = 0.0
            frame["actors"] = actors
            frames.append(frame)
    frames.sort(key=lambda x: x["time"]) 
    return frames
def print_frame(frame: Dict[str, Any], focus: Optional[List[str]] = None) -> None:
    t = frame["time"].isoformat()
    price = frame.get("price", 0.0)
    print(f"{t} | price={price:.4f}")
    actors: Dict[str, Dict[str, float]] = frame.get("actors", {})
    names = focus if (focus and len(focus) > 0) else list(actors.keys())
    for name in names:
        stats = actors.get(name)
        if not stats:
            continue  # continue statement
        cash = stats.get("cash", 0.0)
        pos = stats.get("pos", stats.get("position", 0.0))
        eq = stats.get("equity", 0.0)
        print(f"  {name:<12} cash={cash:>12.2f}  pos={pos:>8.4f}  eq={eq:>12.2f}")
def interactive_replay(frames: List[Dict[str, Any]], speed: float, fps: float, focus: Optional[List[str]]) -> None:
    try:
        import msvcrt
    except Exception:
        play(frames, speed, fps, focus)
        return
    idx = 0
    playing = False
    speed = max(1e-6, float(speed))
    frame_dt_s = 1.0 / max(1.0, float(fps))
    help_text = (
        "Controls: SPACE=play/pause | Left=step back | Right=step forward | r=rewind | +/-=speed | q=quit"
    )
    print(help_text)
    last_wall = time.time()
    while True:
        if msvcrt.kbhit():
            ch = msvcrt.getch()
            if ch in (b" ",):  # space
                playing = not playing
            elif ch in (b"q", b"Q"):
                break  # break statement
            elif ch in (b"r", b"R"):
                idx = 0
                playing = False
                os.system('cls')
                print(help_text)
                print_frame(frames[idx], focus)
            elif ch in (b"+", b"="):
                speed *= 2.0
                print(f"Speed: {speed}x")
            elif ch in (b"-", b"_"):
                speed = max(0.25, speed / 2.0)
                print(f"Speed: {speed}x")
            elif ch == b"\xe0":  # special keys (arrows)
                if msvcrt.kbhit():
                    ch2 = msvcrt.getch()
                    if ch2 == b"K":
                        playing = False
                        idx = max(0, idx - 1)
                        os.system('cls')
                        print(help_text)
                        print_frame(frames[idx], focus)
                    elif ch2 == b"M":
                        playing = False
                        idx = min(len(frames) - 1, idx + 1)
                        os.system('cls')
                        print(help_text)
                        print_frame(frames[idx], focus)
        now = time.time()
        if playing and (now - last_wall) >= (frame_dt_s / speed):
            idx += 1
            if idx >= len(frames):
                idx = len(frames) - 1
                playing = False
            os.system('cls')
            print(help_text)
            print_frame(frames[idx], focus)
            last_wall = now
        time.sleep(0.01)
def play(frames: List[Dict[str, Any]], speed: float, fps: float, focus: Optional[List[str]]) -> None:
    speed = max(1e-6, float(speed))
    frame_dt_s = 1.0 / max(1.0, float(fps))
    for i, frame in enumerate(frames):
        os.system('cls' if os.name == 'nt' else 'clear')
        print_frame(frame, focus)
        time.sleep(frame_dt_s / speed)
def main() -> None:
    ap = argparse.ArgumentParser(description="Replay MarketSim CSV output with controls")
    ap.add_argument("--csv", required=True, help="Path to CSV produced by run_simulation")
    ap.add_argument("--actors", type=str, default="", help="Comma-separated list of actor names to display (default: all)")
    ap.add_argument("--play", action="store_true", help="Start in auto-play mode (non-interactive if msvcrt not available)")
    ap.add_argument("--speed", type=float, default=1.0, help="Playback speed multiplier")
    ap.add_argument("--fps", type=float, default=4.0, help="Frames per second when playing")
    args = ap.parse_args()
    if not os.path.exists(args.csv):
        print(f"CSV not found: {args.csv}")
        sys.exit(1)
    frames = load_frames(args.csv)
    if not frames:
        print("No frames to replay.")
        sys.exit(1)
    focus = [x.strip() for x in args.actors.split(",") if x.strip()] if args.actors else None
    if args.play:
        try:
            import msvcrt
            interactive_replay(frames, args.speed, args.fps, focus)
        except Exception:
            play(frames, args.speed, args.fps, focus)
    else:
        interactive_replay(frames, args.speed, args.fps, focus)
if __name__ == "__main__":
    main()
