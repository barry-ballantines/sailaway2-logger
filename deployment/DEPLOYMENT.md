# Sailaway2 Logger: AWS Deployment Guide

This guide walks through deploying the project from Windows using either PowerShell or Git Bash. Commands assume you have cloned the project and are starting in its root folder.

## What you will deploy

Terraform creates an encrypted, private S3 bucket; an AWS Lambda collector; an EventBridge Scheduler that runs every 10 minutes; CloudFront for the dashboard; and related IAM roles, logs, and an error alarm. You then upload the static website from `site/` to S3.

## 1. Install the tools

Install these tools before deploying:

| Tool | Needed for | Check installation |
| --- | --- | --- |
| Git for Windows (includes Git Bash) | Getting the project and using Git Bash | `git --version` |
| Terraform 1.5 or later | Creating and managing AWS resources | `terraform version` |
| AWS CLI v2 | Configuring AWS access, uploading the site, and checking AWS | `aws --version` |
| Python 3.12 or later | Running the local collector tests | `python --version` |

Official downloads:

- [Git for Windows](https://git-scm.com/download/win)
- [Terraform](https://developer.hashicorp.com/terraform/install)
- [AWS CLI](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html)
- [Python](https://www.python.org/downloads/windows/)

After installing, close and reopen PowerShell or Git Bash so the updated `PATH` is loaded. Run the four check commands above to confirm the tools are available.

## 2. Configure access to your AWS account

You need an AWS account and an IAM identity permitted to create S3, IAM, Lambda, EventBridge Scheduler, CloudFront, and CloudWatch resources. An administrator can grant the required permissions or provide a deployment role.

Do not use root account access keys. If your organization provides AWS IAM Identity Center (SSO), prefer that over long-lived IAM user keys. If you use an IAM access key, it inherits all permissions of that IAM user; avoid using a broadly privileged administrator key when a narrower deployment identity is available. Never put credentials in project files or commit them to Git.

### Option A: IAM access key

If you have an IAM user and your administrator permits access keys:

1. In the AWS Console, open **IAM → Users → your user → Security credentials**.
2. In **Access keys**, choose **Create access key** and select the CLI use case.
3. Create the key and securely save both the access key ID and secret access key. The secret is only shown at creation. Do not send either value in chat or store them in the repository.
4. Configure a named AWS CLI profile as shown below. The profile stores credentials in your home directory (under `.aws`), not in this project.

PowerShell:

```powershell
aws configure --profile sailaway2-logger
```

Git Bash:

```bash
aws configure --profile sailaway2-logger
```

When prompted, enter the access key ID and secret access key. Set the default region to `eu-west-1` and output format to `json`.

### Option B: AWS IAM Identity Center (SSO)

If your organization gave you SSO access, configure and sign in to that profile instead of creating an access key.

PowerShell:

```powershell
aws configure sso
aws sso login --profile YOUR_PROFILE_NAME
$env:AWS_PROFILE = "YOUR_PROFILE_NAME"
```

Git Bash:

```bash
aws configure sso
aws sso login --profile YOUR_PROFILE_NAME
export AWS_PROFILE="YOUR_PROFILE_NAME"
```

Replace `YOUR_PROFILE_NAME` with the profile name you chose during SSO setup.

### Select and verify the profile

For the access-key profile, select it in the current terminal session:

PowerShell:

```powershell
$env:AWS_PROFILE = "sailaway2-logger"
aws sts get-caller-identity
```

Git Bash:

```bash
export AWS_PROFILE="sailaway2-logger"
aws sts get-caller-identity
```

For SSO, use the profile name you configured instead. The identity command should succeed and show the AWS account ID and the IAM user or assumed role that will deploy resources. No account ID needs to be entered in Terraform; the AWS CLI profile supplies authentication, while Terraform's `region` variable selects the deployment region.

If it fails with a credentials error, confirm the profile name and sign in/configure it again. Keep the same terminal open for the remaining commands so the selected `AWS_PROFILE` stays active.

## 3. Choose deployment settings

The Terraform settings are in `deployment/variables.tf`. Defaults are:

- Region: `eu-west-1` (Europe/Ireland)
- Resource name prefix: `sailaway2-logger`
- Boat numbers: `29996`
- History limit: `1000` readings per boat
- Collector enabled: `true`

You can keep the defaults or supply your own values to `terraform plan` and `terraform apply`. Boat numbers must be comma-separated numbers, for example `29996,12345`. The prefix must be lowercase letters, digits, or hyphens and 2–21 characters long. Set `collector_enabled=false` to disable scheduled collection without removing the deployment.

## 4. Run the collector tests

From the project root, run:

PowerShell:

```powershell
python -m unittest discover -s .\lambda\tests -v
```

Git Bash:

```bash
python -m unittest discover -s lambda/tests -v
```

Proceed if the tests pass.

## 5. Initialize Terraform

From the project root, change into `deployment/` and initialize the providers.

PowerShell:

```powershell
Set-Location .\deployment
terraform init
```

Git Bash:

```bash
cd deployment
terraform init
```

Run all remaining Terraform and AWS commands in this same terminal and directory. Terraform keeps its state locally in `deployment/`; protect this state file because it records details about your infrastructure. Do not commit it.

## 6. Review the Terraform plan

The example deploys two boats. Replace the sample boat numbers if needed.

PowerShell:

```powershell
terraform plan `
  -var="region=eu-west-1" `
  -var="name_prefix=sailaway2-logger" `
  -var="boat_numbers=29996,12345" `
  -var="history_limit=1000"
```

Git Bash:

```bash
terraform plan \
  -var="region=eu-west-1" \
  -var="name_prefix=sailaway2-logger" \
  -var="boat_numbers=29996,12345" \
  -var="history_limit=1000"
```

Review the plan and make sure it targets the intended AWS account and region. Stop if anything is unexpected.

## 7. Create the AWS resources

Use the same settings as the plan:

PowerShell:

```powershell
terraform apply `
  -var="region=eu-west-1" `
  -var="name_prefix=sailaway2-logger" `
  -var="boat_numbers=29996,12345" `
  -var="history_limit=1000"
```

Git Bash:

```bash
terraform apply \
  -var="region=eu-west-1" \
  -var="name_prefix=sailaway2-logger" \
  -var="boat_numbers=29996,12345" \
  -var="history_limit=1000"
```

Review the plan shown by Terraform and enter `yes` to confirm. CloudFront distribution creation can take several minutes.

## 8. Upload the website

Run these commands from `deployment/`. They get the bucket name from Terraform and upload files from the sibling `site/` folder.

PowerShell:

```powershell
$bucket = terraform output -raw site_bucket_name
aws s3 sync ..\site "s3://$bucket/" --cache-control "public,max-age=3600"
aws s3 cp ..\site\index.html "s3://$bucket/index.html" `
  --content-type "text/html; charset=utf-8" `
  --cache-control "no-cache,max-age=0,must-revalidate"
```

Git Bash:

```bash
bucket=$(terraform output -raw site_bucket_name)
aws s3 sync ../site "s3://$bucket/" --cache-control "public,max-age=3600"
aws s3 cp ../site/index.html "s3://$bucket/index.html" \
  --content-type "text/html; charset=utf-8" \
  --cache-control "no-cache,max-age=0,must-revalidate"
```

## 9. Wait for CloudFront and open the dashboard

PowerShell:

```powershell
$distributionId = terraform output -raw cloudfront_distribution_id
$websiteUrl = terraform output -raw website_url
aws cloudfront wait distribution-deployed --id $distributionId
aws cloudfront create-invalidation --distribution-id $distributionId --paths "/*"
Write-Output "Open $websiteUrl/?nr=29996"
Start-Process "$websiteUrl/?nr=29996"
```

Git Bash:

```bash
distribution_id=$(terraform output -raw cloudfront_distribution_id)
website_url=$(terraform output -raw website_url)
aws cloudfront wait distribution-deployed --id "$distribution_id"
aws cloudfront create-invalidation --distribution-id "$distribution_id" --paths "/*"
printf 'Open %s/?nr=29996\n' "$website_url"
```

Replace `29996` with a boat number included in `boat_numbers`. The schedule scans every 10 minutes, so the first reading may take up to 10 minutes to appear.

## 10. Check the collector

The Lambda function name is `<name_prefix>-collector`; with the example prefix it is `sailaway2-logger-collector`. A manual invocation runs a real scan and writes readings to S3.

PowerShell:

```powershell
aws lambda invoke --region eu-west-1 `
  --function-name "sailaway2-logger-collector" `
  --cli-binary-format raw-in-base64-out `
  --payload "{}" response.json
Get-Content .\response.json
```

Git Bash:

```bash
aws lambda invoke \
  --region eu-west-1 \
  --function-name "sailaway2-logger-collector" \
  --cli-binary-format raw-in-base64-out \
  --payload '{}' response.json
cat response.json
```

The response should include the updated boat numbers. If invocation fails, check the CloudWatch log group `/aws/lambda/sailaway2-logger-collector` in the AWS Console. For a different prefix, replace the example function and log-group names.

## 11. Updating or removing the deployment

For Lambda code, boat-number, or history-limit changes, run `terraform plan` and `terraform apply` again from `deployment/` using the new values. Terraform packages `lambda/app.py` automatically.

To stop scheduled collection without uninstalling the logger, apply the configuration with `collector_enabled=false`:

PowerShell:

```powershell
terraform apply -var="collector_enabled=false"
```

Git Bash:

```bash
terraform apply -var="collector_enabled=false"
```

To restart scheduled collection, apply with `collector_enabled=true`:

PowerShell:

```powershell
terraform apply -var="collector_enabled=true"
```

Git Bash:

```bash
terraform apply -var="collector_enabled=true"
```

If you use non-default values for `region`, `name_prefix`, `boat_numbers`, or `history_limit`, include those values in the stop and restart commands to keep the deployment unchanged.

For website-only changes, repeat the upload in step 8 and invalidate CloudFront as in step 9.

To destroy the deployment, first delete all objects from its S3 bucket; this includes both website files and boat histories. This is destructive and permanently removes those stored readings.

PowerShell:

```powershell
$bucket = terraform output -raw site_bucket_name
aws s3 rm "s3://$bucket/" --recursive
terraform destroy `
  -var="region=eu-west-1" `
  -var="name_prefix=sailaway2-logger" `
  -var="boat_numbers=29996,12345" `
  -var="history_limit=1000"
```

Git Bash:

```bash
bucket=$(terraform output -raw site_bucket_name)
aws s3 rm "s3://$bucket/" --recursive
terraform destroy \
  -var="region=eu-west-1" \
  -var="name_prefix=sailaway2-logger" \
  -var="boat_numbers=29996,12345" \
  -var="history_limit=1000"
```

Use the same Terraform variable values as the deployment. Review the destruction plan and enter `yes` to confirm.

## Architecture and cost

- EventBridge Scheduler invokes an ARM64 Lambda every 10 minutes to read Sailaway2 boat pages.
- The collector stores each boat's rolling history at `data/<boat-number>.json` in a private S3 bucket.
- CloudFront serves the static dashboard and data over HTTPS. The bucket is not public.
- CloudWatch retains Lambda logs for 30 days and has an alarm for Lambda errors.
- The boat page must be publicly fetchable without login. If its markup changes, update the parser in `lambda/app.py` and tests in `lambda/tests/test_collector.py`.

Costs depend on AWS pricing, free-tier eligibility, number of boats, and site traffic. For a small deployment they may be low, but this is not a pricing quote. Check the [AWS Pricing Calculator](https://calculator.aws/) before deploying. Cost references: [Lambda](https://aws.amazon.com/lambda/pricing/), [EventBridge](https://aws.amazon.com/eventbridge/pricing/), [S3](https://aws.amazon.com/s3/pricing/), and [CloudFront](https://aws.amazon.com/cloudfront/pricing/pay-as-you-go/).
