"""Problem 1 diagram with the security changes marked.
Render: python3 architecture-security.py (same requirements as ../problem1/architecture.py)"""
import contextlib
import os
import pathlib
import runpy
import tempfile

import cairosvg

HERE = pathlib.Path(__file__).resolve().parent


@contextlib.contextmanager
def inside(path):
    old = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(old)


# build the base diagram; its own PNG goes to a throwaway directory
with tempfile.TemporaryDirectory() as tmp, inside(tmp):
    base = runpy.run_path(str(HERE.parent / "problem1" / "architecture.py"))

out, text, icon, W = base["out"], base["text"], base["icon"], base["W"]
H = base["H"] + 190
RED = "#c7131f"


def badge(x, y, n):
    out.append(f'<circle cx="{x}" cy="{y}" r="16" fill="{RED}" stroke="white" stroke-width="2"/>')
    text(x, y + 5, str(n), color="white", bold=True, size=14)


icon(1600, 1105, "aws/security/key-management-service.png", "KMS, CloudTrail,", "GuardDuty")

badge(610, 68, 1)                                   # WAF
for x in (228, 801, 1375):                          # ALB locked to CloudFront
    badge(x - 40, 405, 2)
for x in (280, 735, 1190):                          # data tier
    badge(x, 975, 3)
badge(700, 597, 4)                                  # pod identity
badge(1648, 870, 5)                                 # secrets
badge(1648, 355, 6)                                 # private EKS API
badge(1648, 1115, 7)                                # audit and detection
badge(1108, 68, 8)                                  # MFA
badge(1420, 735, 9)                                 # endpoint policies

LEGEND = [
    "1  WAF managed rules and rate limits",
    "2  ALB accepts CloudFront only, TLS",
    "3  SG from app nodes only, TLS, encrypted",
    "4  Least-privilege IAM role per workload",
    "5  Secrets Manager with rotation",
    "6  Private EKS API, RBAC",
    "7  KMS keys, immutable CloudTrail, GuardDuty",
    "8  MFA on sign-in",
    "9  VPC endpoint policies",
]
for i, line in enumerate(LEGEND):
    text(60 + (i // 3) * 560, base["H"] + 45 + (i % 3) * 36, line, anchor="start", color=RED, bold=True, size=17)

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
       'font-family="DejaVu Sans, Arial, sans-serif"><defs><marker id="a" markerWidth="9" markerHeight="9" '
       'refX="8" refY="4.5" orient="auto" markerUnits="userSpaceOnUse"><path d="M0,0 L9,4.5 L0,9 z" fill="#545b64"/>'
       f'</marker></defs><rect width="{W}" height="{H}" fill="white"/>{"".join(out)}</svg>')
cairosvg.svg2png(bytestring=svg.encode(), write_to=str(HERE / "architecture-security.png"), output_width=W * 2)
