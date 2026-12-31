"""Render the diagram: pip install diagrams (needs Graphviz), then python3 architecture.py"""
from diagrams import Cluster, Diagram, Edge
from diagrams.aws.compute import EKS
from diagrams.aws.database import Aurora, ElastiCache
from diagrams.aws.integration import SQS
from diagrams.aws.management import Cloudwatch
from diagrams.aws.network import ALB, CloudFront, Route53
from diagrams.aws.security import Cognito, WAF
from diagrams.aws.storage import S3
from diagrams.onprem.client import Users

graph = {"fontsize": "22", "pad": "0.4", "nodesep": "0.7", "ranksep": "1.1", "splines": "spline"}

with Diagram("Spot trading platform on AWS (ap-southeast-1)", filename="architecture",
             outformat="png", show=False, direction="LR", graph_attr=graph):
    users = Users("Traders")

    with Cluster("Edge"):
        dns = Route53("Route 53")
        cdn = CloudFront("CloudFront\n+ WAF")
        spa = S3("S3\nweb app")

    auth = Cognito("Cognito")

    with Cluster("VPC, 3 Availability Zones"):
        alb = ALB("ALB")
        with Cluster("EKS"):
            api = EKS("Order API")
            relay = EKS("Outbox relay")
            engine = EKS("Matching engine\nprimary + standby")
            ws = EKS("WebSocket +\nmarket data")
        db = Aurora("Aurora PostgreSQL\nMulti-AZ")
        cache = ElastiCache("ElastiCache\nValkey")

    queue = SQS("SQS FIFO\ngroup = pair")
    archive = S3("S3\ntrade archive")
    obs = Cloudwatch("CloudWatch\n+ X-Ray")

    users >> dns >> cdn
    cdn >> Edge(label="static") >> spa
    users >> Edge(label="sign in", style="dashed") >> auth
    cdn >> Edge(label="REST, WebSocket") >> alb
    alb >> api
    alb >> ws
    api >> Edge(label="1. reserve funds\n+ outbox") >> db
    db >> Edge(label="2. read outbox") >> relay
    relay >> Edge(label="3. publish") >> queue
    queue >> Edge(label="4. consume") >> engine
    engine >> Edge(label="5. trades, balances") >> db
    engine >> Edge(label="6. book, events") >> cache
    cache >> Edge(label="7. pub/sub") >> ws
    db >> Edge(label="export", style="dashed") >> archive
    engine >> Edge(label="metrics, traces", style="dashed") >> obs
