# LiveKit server and LiveKit SIP on one instance with a public IP and host networking: WebRTC and
# SIP media need direct UDP. Caddy terminates TLS for signalling. Redis on the box holds room state
# for this single node; a second node would move it to ElastiCache.
data "aws_ami" "al2023" {
  most_recent = true
  owners      = ["amazon"]
  filter {
    name   = "name"
    values = ["al2023-ami-*-arm64"]
  }
}

resource "aws_iam_role" "livekit" {
  name = "vr-livekit-${var.env}"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "ec2.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.livekit.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore" # shell over SSM, no SSH port
}

resource "aws_iam_role_policy" "livekit_secret" {
  role = aws_iam_role.livekit.id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = ["secretsmanager:GetSecretValue"], Resource = [aws_secretsmanager_secret.app.arn] }]
  })
}

resource "aws_iam_instance_profile" "livekit" {
  name = "vr-livekit-${var.env}"
  role = aws_iam_role.livekit.name
}

resource "aws_instance" "livekit" {
  ami                         = data.aws_ami.al2023.id
  instance_type               = "c7g.large" # 2 vCPU: about 100 concurrent audio calls
  subnet_id                   = module.vpc.public_subnets[0]
  vpc_security_group_ids      = [aws_security_group.livekit.id]
  iam_instance_profile        = aws_iam_instance_profile.livekit.name
  associate_public_ip_address = true
  monitoring                  = true
  ebs_optimized               = true
  metadata_options {
    http_tokens = "required" # IMDSv2 only
  }
  root_block_device {
    volume_size = 20
    encrypted   = true
  }
  user_data = templatefile("${path.module}/livekit-user-data.sh.tftpl", {
    domain     = var.livekit_domain
    secret_arn = aws_secretsmanager_secret.app.arn
    region     = var.region
  })
  tags = { Name = "vr-livekit-${var.env}" }
}

resource "aws_eip" "livekit" {
  instance = aws_instance.livekit.id
  domain   = "vpc"
}

output "livekit_public_ip" {
  description = "Point var.livekit_domain at this address; Twilio's SIP trunk origination URI goes here too"
  value       = aws_eip.livekit.public_ip
}
