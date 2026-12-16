module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 6.0"

  name               = "vr-${var.env}"
  cidr               = "10.80.0.0/16"
  azs                = ["${var.region}a", "${var.region}b"]
  public_subnets     = ["10.80.0.0/24", "10.80.1.0/24"]
  private_subnets    = ["10.80.10.0/24", "10.80.11.0/24"]
  database_subnets   = ["10.80.20.0/24", "10.80.21.0/24"]
  enable_nat_gateway = true
  # One NAT: calls to Deepgram, ElevenLabs and the LLM API leave from one fixed IP.
  single_nat_gateway = true
}

resource "aws_security_group" "alb" {
  name   = "vr-alb-${var.env}"
  vpc_id = module.vpc.vpc_id
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "app" {
  name   = "vr-app-${var.env}"
  vpc_id = module.vpc.vpc_id
  ingress {
    from_port       = 8070
    to_port         = 8070
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }
  egress {
    description = "speech and model APIs over HTTPS, LiveKit, database"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "data" {
  name   = "vr-data-${var.env}"
  vpc_id = module.vpc.vpc_id
  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.app.id]
  }
  ingress {
    from_port       = 6379
    to_port         = 6379
    protocol        = "tcp"
    security_groups = [aws_security_group.app.id]
  }
}

# LiveKit media: WebRTC over UDP straight to the instance (no load balancer in the media path).
resource "aws_security_group" "livekit" {
  name   = "vr-livekit-${var.env}"
  vpc_id = module.vpc.vpc_id
  ingress {
    description = "signalling (TLS terminated by Caddy on the instance)"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  ingress {
    description = "ICE over TCP fallback"
    from_port   = 7881
    to_port     = 7881
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  ingress {
    description = "WebRTC media"
    from_port   = 50000
    to_port     = 60000
    protocol    = "udp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  ingress {
    description = "SIP signalling from the Twilio signalling ranges, see README"
    from_port   = 5060
    to_port     = 5061
    protocol    = "tcp"
    cidr_blocks = ["54.172.60.0/30", "54.244.51.0/30", "54.171.127.192/30", "35.156.191.128/30"]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
