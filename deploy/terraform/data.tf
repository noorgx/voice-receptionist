resource "aws_db_instance" "main" {
  identifier                   = "vr-${var.env}"
  engine                       = "postgres"
  engine_version               = "17"
  instance_class               = "db.t4g.small"
  allocated_storage            = 20
  max_allocated_storage        = 200
  db_name                      = "voice"
  username                     = "voice"
  manage_master_user_password  = true
  db_subnet_group_name         = module.vpc.database_subnet_group_name
  vpc_security_group_ids       = [aws_security_group.data.id]
  multi_az                     = var.env == "prod"
  storage_encrypted            = true
  backup_retention_period      = 14
  deletion_protection          = var.env == "prod"
  skip_final_snapshot          = var.env != "prod"
  performance_insights_enabled = true
}

# DATABASE_URL, LIVEKIT_API_KEY/SECRET, DEEPGRAM_API_KEY, ELEVEN_API_KEY, ANTHROPIC_API_KEY and the
# CalDAV or Google Calendar credentials are set outside Terraform.
resource "aws_secretsmanager_secret" "app" {
  name = "vr/${var.env}/app"
}
