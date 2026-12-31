"""AWS Organizations layout. Render: pip install diagrams cairosvg && python3 organization.py"""
import base64
import pathlib

import cairosvg
import diagrams

ICONS = pathlib.Path(diagrams.__file__).parent.parent / "resources"
W, H = 1400, 560
out = []


def text(x, y, s, size=15, bold=False, color="#232f3e"):
    out.append(f'<text x="{x}" y="{y}" text-anchor="middle" font-size="{size}" fill="{color}" '
               f'font-weight="{"bold" if bold else "normal"}">{s}</text>')


def box(x, y, w, h, title, color):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="none" stroke="{color}" '
               'stroke-width="1.8"/>')
    text(x + w / 2, y + 24, title, bold=True, color=color)


def account(x, y, name, *lines):
    data = base64.b64encode((ICONS / "aws/management/organizations-account.png").read_bytes()).decode()
    out.append(f'<image x="{x - 32}" y="{y}" width="64" height="64" href="data:image/png;base64,{data}"/>')
    text(x, y + 84, name, bold=True)
    for i, line in enumerate(lines):
        text(x, y + 106 + i * 19, line, size=13)


def line(points):
    path = " ".join(f"{x},{y}" for x, y in points)
    out.append(f'<polyline points="{path}" fill="none" stroke="#545b64" stroke-width="1.8"/>')


box(540, 20, 320, 210, "AWS Organizations", "#c7131f")
account(700, 56, "Management", "Organizations, billing,", "IAM Identity Center")
line([(700, 230), (700, 260)])
line([(360, 260), (1040, 260)])
line([(360, 260), (360, 290)])
line([(1040, 260), (1040, 290)])

box(40, 290, 640, 240, "Security OU", "#3b48cc")
account(200, 330, "Log archive", "Organization CloudTrail,", "Flow Logs, S3 Object Lock")
account(520, 330, "Security", "GuardDuty and Security Hub", "delegated administrator")

box(720, 290, 640, 240, "Workloads OU", "#3f8624")
account(880, 330, "Production", "Trading platform")
account(1200, 330, "Non-production", "Dev and staging,", "no real data")

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
       f'font-family="DejaVu Sans, Arial, sans-serif"><rect width="{W}" height="{H}" fill="white"/>'
       f'{"".join(out)}</svg>')
cairosvg.svg2png(bytestring=svg.encode(), write_to=str(pathlib.Path(__file__).with_name("organization.png")),
                 output_width=W * 2)
