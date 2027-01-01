terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  type    = string
  default = "eu-west-1"
}

variable "project_prefix" {
  type    = string
  default = "sa-financial-pulse"
}

data "aws_caller_identity" "current" {}

resource "aws_s3_bucket" "lake" {
  bucket = "${var.project_prefix}-lake-${data.aws_caller_identity.current.account_id}"
}

resource "aws_s3_bucket_public_access_block" "lake" {
  bucket = aws_s3_bucket.lake.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_versioning" "lake" {
  bucket = aws_s3_bucket.lake.id

  versioning_configuration {
    status = "Enabled"
  }
}

data "aws_iam_policy_document" "lake_rw" {
  statement {
    sid    = "ListScopedBucket"
    effect = "Allow"
    actions = [
      "s3:ListBucket",
      "s3:GetBucketLocation",
    ]
    resources = [aws_s3_bucket.lake.arn]

    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values = [
        "",
        "raw/*",
        "silver/*",
      ]
    }
  }

  statement {
    sid    = "ReadWriteRawAndSilverObjects"
    effect = "Allow"
    actions = [
      "s3:GetObject",
      "s3:PutObject",
      "s3:DeleteObject",
    ]
    resources = [
      "${aws_s3_bucket.lake.arn}/raw/*",
      "${aws_s3_bucket.lake.arn}/silver/*",
    ]
  }
}

resource "aws_iam_policy" "lake_rw" {
  name   = "${var.project_prefix}-s3-lake-rw"
  policy = data.aws_iam_policy_document.lake_rw.json
}

output "bucket_name" {
  value = aws_s3_bucket.lake.bucket
}

output "region" {
  value = var.aws_region
}

output "policy_arn" {
  value = aws_iam_policy.lake_rw.arn
}