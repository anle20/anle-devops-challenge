"""Render: pip install diagrams cairosvg && python3 architecture.py
The diagrams package is only used for its official AWS icons."""
import base64
import pathlib

import cairosvg
import diagrams

ICONS = pathlib.Path(diagrams.__file__).parent.parent / "resources"
W, H = 1760, 1310
out = []


def box(x, y, w, h, label, stroke, fill="none", dash="", at="top-left"):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" '
               f'stroke="{stroke}" stroke-width="1.8" stroke-dasharray="{dash}"/>')
    vertical, side = at.split("-")
    text(x + 12 if side == "left" else x + w - 12, y + 22 if vertical == "top" else y + h - 12, label,
         anchor="start" if side == "left" else "end", color=stroke, bold=True)


def text(x, y, s, anchor="middle", color="#232f3e", bold=False, size=15):
    weight = "bold" if bold else "normal"
    out.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" '
               f'font-weight="{weight}" font-size="{size}">{s}</text>')


def icon(x, y, path, *lines, size=64):
    """x is the centre of the icon, y its top."""
    data = base64.b64encode((ICONS / path).read_bytes()).decode()
    out.append(f'<image x="{x - size / 2}" y="{y}" width="{size}" height="{size}" '
               f'href="data:image/png;base64,{data}"/>')
    for i, line in enumerate(lines):
        text(x, y + size + 18 + i * 18, line)


def arrow(points, label="", lx=0, ly=0, dash=""):
    path = " ".join(f"{x},{y}" for x, y in points)
    out.append(f'<polyline points="{path}" fill="none" stroke="#545b64" stroke-width="1.8" '
               f'stroke-dasharray="{dash}" marker-end="url(#a)"/>')
    if label:
        text(lx, ly, label, size=14)


# ---- outside the VPC, top row
text(880, 30, "Spot trading platform on AWS, ap-southeast-1", bold=True, size=22)
icon(80, 60, "onprem/client/users.png", "Traders")
icon(270, 60, "aws/network/route-53.png", "Route 53")
icon(560, 60, "aws/network/cloudfront.png", "CloudFront + WAF")
icon(830, 60, "aws/storage/simple-storage-service-s3.png", "S3 (web app)")
icon(1060, 60, "aws/security/cognito.png", "Cognito (sign-in)")
arrow([(118, 92), (232, 92)], "DNS", 175, 82)
arrow([(312, 92), (518, 92)], "HTTPS", 415, 82)
arrow([(602, 92), (792, 92)], "static", 700, 82)

# ---- VPC and availability zones
box(30, 190, 1400, 1095, "VPC 10.0.0.0/16", "#8c4fff")
AZ = [(60, "a", 280), (515, "b", 735), (970, "c", 1190)]
for x, az, _ in AZ:
    box(x, 290, 430, 950, f"Availability Zone {az}", "#147eba", dash="7 5", at="top-right")

# public subnets
for i, (x, az, cx) in enumerate(AZ):
    box(x + 15, 325, 400, 170, "Public subnet /24", "#3f8624", fill="#f2f8ee", at="top-right")
    icon(cx - 100, 360, "aws/network/elb-application-load-balancer.png", "ALB")
    icon(cx + 90, 360, "aws/network/nat-gateway.png", "NAT Gateway")

# private application subnets
for x, az, cx in AZ:
    box(x + 15, 520, 400, 390, "Private app subnet /20", "#00766e", fill="#eef8f7", at="bottom-left")
box(90, 560, 1280, 330, "Amazon EKS worker nodes (spread across zones)", "#d45b07", dash="3 3")
for i, (x, az, cx) in enumerate(AZ):
    icon(cx - 90, 605, "aws/compute/ec2.png", "Karpenter node", "On-Demand")
    icon(cx + 90, 605, "aws/compute/ec2.png", "Karpenter node", "Spot")
for cx in (280, 735):
    icon(cx, 755, "aws/compute/ec2.png", "System node group", "(Karpenter, add-ons)")
text(1190, 800, "Karpenter adds and removes", color="#d45b07")
text(1190, 820, "nodes for pending pods", color="#d45b07")

# private data subnets
for x, az, cx in AZ:
    box(x + 15, 935, 400, 285, "Private data subnet /24 (no internet route)", "#3b48cc", fill="#f0f1fc", at="bottom-left")
for (x, az, cx), aurora, valkey in zip(AZ, ("writer", "reader", "reader"), ("primary", "replica", "replica")):
    icon(cx - 90, 995, "aws/database/aurora.png", "Aurora PostgreSQL", aurora)
    icon(cx + 90, 995, "aws/database/elasticache.png", "ElastiCache Valkey", valkey)
text(735, 1266, "Aurora replicates storage across the 3 zones; a reader is promoted if the writer fails")

# ---- internet gateway and traffic
icon(560, 190, "aws/network/internet-gateway.png", size=56)
text(600, 222, "Internet Gateway", anchor="start")
arrow([(560, 146), (560, 188)], "REST, WebSocket", 640, 172)
arrow([(532, 218), (180, 218), (180, 358)])
arrow([(560, 248), (560, 270), (635, 270), (635, 358)])
arrow([(590, 240), (1090, 240), (1090, 358)])
for _, _, cx in AZ:
    arrow([(cx - 100, 450), (cx - 100, 558)])                 # ALB -> pods
    arrow([(cx + 90, 558), (cx + 90, 450)], dash="6 4")        # egress -> NAT
    arrow([(cx + 60, 892), (cx + 60, 955)])                    # apps -> data
text(300, 512, "requests", anchor="start", size=13)
text(380, 540, "egress", anchor="start", size=13)

# ---- regional services, reached through VPC endpoints
box(1470, 190, 260, 1095, "Regional AWS services", "#545b64", fill="#fafafa")
for y, path, lines in (
    (240, "aws/compute/elastic-kubernetes-service.png", ("EKS control plane", "(AWS managed)")),
    (390, "aws/integration/simple-queue-service-sqs.png", ("SQS FIFO", "(order queue)")),
    (540, "aws/compute/ec2-container-registry.png", ("ECR",)),
    (680, "aws/security/secrets-manager.png", ("Secrets Manager",)),
    (820, "aws/storage/simple-storage-service-s3.png", ("S3 (archive, backups)",)),
    (970, "aws/management/cloudwatch.png", ("CloudWatch",)),
):
    icon(1600, y, path, *lines)
arrow([(1370, 720), (1468, 720)])
text(1420, 690, "VPC", size=13)
text(1420, 708, "endpoints", size=13)

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
       'font-family="DejaVu Sans, Arial, sans-serif"><defs><marker id="a" markerWidth="9" markerHeight="9" '
       'refX="8" refY="4.5" orient="auto" markerUnits="userSpaceOnUse"><path d="M0,0 L9,4.5 L0,9 z" fill="#545b64"/>'
       f'</marker></defs><rect width="{W}" height="{H}" fill="white"/>{"".join(out)}</svg>')
cairosvg.svg2png(bytestring=svg.encode(), write_to="architecture.png", output_width=W * 2)
