# Sailaway2 Boat Logger

Collects each configured boat's last-position time (UTC), magnetic heading, and speed from its public Sailaway2 boat page. A static dashboard displays the latest sample and retained history grouped by UTC hour, with average magnetic heading and speed for each hour and expandable individual readings.

## How it works

- EventBridge Scheduler invokes an AWS Lambda function every 10 minutes.
- The collector reads the Sailaway2 page at `https://sailaway.world/cgi-bin/sailaway3/page.pl?p=boat&nr=<boat-number>&nr2=`.
- It reads the UTC value shown beside **Last position update** and the values in **Heading (magnetic)/speed**. It does not confuse these with true heading or GPS course/speed.
- Readings are stored in `data/<boat-number>.json` in a private S3 bucket. Identical consecutive scans are not duplicated; each boat's history is capped at 1,000 readings by default.
- CloudFront serves the static dashboard and data over HTTPS. The dashboard accepts a boat number in its `nr` query parameter, such as `https://<distribution-domain>/?nr=29996`.

## Configure and deploy

Requirements: Terraform 1.5 or later, AWS CLI with credentials configured for the target account, and PowerShell.

From the project directory, set the boats and apply the infrastructure:

```powershell
$boatNumbers = "29996,12345"
Set-Location .\deployment
terraform init
terraform apply -var="boat_numbers=$boatNumbers" -var="region=eu-west-1"
```

`boat_numbers` is a comma-separated list; every listed boat is scanned on each schedule run. `history_limit` controls the maximum distinct readings retained per boat. `collector_enabled` controls whether the schedule invokes the collector and defaults to `true`. For example:

```powershell
terraform apply -var="boat_numbers=29996" -var="history_limit=2000" -var="region=eu-west-1"
```

To stop scheduled collection without removing the deployment:

```powershell
terraform apply -var="collector_enabled=false"
```

To resume scheduled collection:

```powershell
terraform apply -var="collector_enabled=true"
```

When your deployment uses non-default values for other variables, include those values in the stop and restart commands as well.

After Terraform finishes, publish the static files and invalidate the CloudFront cache:

```powershell
$bucket = terraform output -raw site_bucket_name
$distributionId = terraform output -raw cloudfront_distribution_id
$websiteUrl = terraform output -raw website_url
aws cloudfront wait distribution-deployed --id $distributionId
aws s3 sync ..\site "s3://$bucket/" --cache-control "public,max-age=3600"
aws s3 cp ..\site\index.html "s3://$bucket/index.html" --content-type "text/html; charset=utf-8" --cache-control "no-cache,max-age=0,must-revalidate"
aws cloudfront create-invalidation --distribution-id $distributionId --paths "/*"
Write-Output "Website: $websiteUrl"
```

Terraform manages the infrastructure; the AWS CLI commands upload the static website, so a separate deployment script is not required. Terraform state is kept locally in the `deployment` directory by default; use a protected remote backend before team or production use. The boat page must be publicly fetchable without a login. If the page's HTML changes, update the parser and its tests in `lambda/app.py` and `lambda/tests/test_collector.py`.

The Terraform files are in the `deployment` directory. To preview changes without applying them, run `terraform plan` with the same variables, for example:

```powershell
Set-Location .\deployment
terraform plan -var="region=eu-west-1" -var="boat_numbers=29996,12345"
```

To remove the infrastructure, run `terraform destroy` after configuring the same Terraform state. The S3 bucket intentionally refuses force deletion while it contains site assets or readings; empty the bucket first if you want to delete it.

To run the parser/history tests locally:

```powershell
python -m unittest discover -s lambda/tests -v
```

See [DEPLOYMENT.md](deployment/DEPLOYMENT.md) for the architecture decision and indicative costs.
