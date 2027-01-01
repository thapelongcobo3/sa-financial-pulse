# 0001: AWS region

**Decision:** build in Europe (Ireland), `eu-west-1`.

**Why:** enabled by default, generally cheaper than Cape Town, new features arrive first, and most documentation and examples assume it. Latency to South Africa doesn't matter for a batch pipeline.

**Trade-off:** data leaves South Africa. The data here is public share prices, so data residency is a lower concern for this project; a South African production deployment with personal data would use `af-south-1`.

**How to change it:** the region is a single variable in the Terraform configuration (`var.aws_region`) and in the AWS CLI profile (`pulse`); resources would need to be recreated in the new region.