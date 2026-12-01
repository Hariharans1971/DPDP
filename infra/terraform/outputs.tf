output "vpc_id" {
  value = aws_vpc.main.id
}

output "artifacts_bucket_name" {
  value = aws_s3_bucket.artifacts.id
}

output "kms_key_arn" {
  value = aws_kms_key.data_at_rest.arn
}

output "ecs_cluster_name" {
  value = aws_ecs_cluster.main.name
}
