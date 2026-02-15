import json
import subprocess
import sys

def main():
    # Run the comparison demo and capture stdout
    p = subprocess.run(
        [sys.executable, "sovereign_agent/run_comparison_demo.py"],
        capture_output=True,
        text=True
    )

    out = p.stdout.strip()
    if p.returncode != 0:
        print(p.stdout)
        print(p.stderr)
        raise SystemExit(p.returncode)

    # Save full log
    with open("sovereign_agent/metrics/judge_summary.txt", "w", encoding="utf-8") as f:
        f.write(out + "\n")

    print("Saved: sovereign_agent/metrics/judge_summary.txt")

if __name__ == "__main__":
    main()
