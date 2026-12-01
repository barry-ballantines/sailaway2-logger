output "website_url" {
  description = "HTTPS dashboard URL. Add a boat number with ?nr=<boat-number>."
  value       = "https://${aws_cloudfront_distribution.site.domain_name}"
}

output "site_bucket_name" {
  description = "S3 bucket containing the static site and readings."
  value       = aws_s3_bucket.site.bucket
}

output "cloudfront_distribution_id" {
  description = "CloudFront distribution to invalidate after site updates."
  value       = aws_cloudfront_distribution.site.id
}

output "configured_boat_numbers" {
  description = "Boat numbers scanned every ten minutes."
  value       = local.boat_numbers
}
