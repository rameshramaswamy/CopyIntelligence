provider "aws" {
  region = "us-east-1"
}

# 1. Container Registry
resource "aws_ecr_repository" "genie_core" {
  name                 = "genie-ai-core"
  image_tag_mutability = "MUTABLE"
  image_scanning_configuration {
    scan_on_push = true
  }
}

# 2. Database (PostgreSQL)
resource "aws_db_instance" "genie_db" {
  allocated_storage    = 20
  storage_type         = "gp2"
  engine               = "postgres"
  engine_version       = "15.4"
  instance_class       = "db.t3.micro"
  db_name              = "genie_ai"
  username             = var.db_username
  password             = var.db_password
  parameter_group_name = "default.postgres15"
  skip_final_snapshot  = true
  publicly_accessible  = false
}