
import os, sys, subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "test_results")
os.makedirs(OUT, exist_ok=True)
cmd = [sys.executable, "-m", "pytest", "tests", "-v", "-rA", "-p", "no:cacheprovider",
       "-W", "ignore::DeprecationWarning", f"--junitxml={os.path.join(OUT, 'junit.xml')}"]
res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
report = res.stdout + "\n" + res.stderr
with open(os.path.join(OUT, "pytest_report.txt"), "w", encoding="utf-8") as f:
    f.write(report)
