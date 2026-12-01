# Sailaway2 logger deployment

This document records the current deployment decision for the Sailaway2 boat logger.

## Chosen approach

- Run one scan every 10 minutes with Amazon EventBridge Scheduler (about 4,320 scans per 30-day month) for each configured boat.
- Invoke an ARM64 AWS Lambda function to fetch `https://sailaway.world/cgi-bin/sailaway3/page.pl?p=boat&nr=<boat-number>&nr2=` and extract the source's **Last position update** timestamp (UTC), **Heading (magnetic)**, and speed.
- Configure scanned boat numbers with the comma-separated `BoatNumbers` deployment parameter. Each boat's rolling history is stored at `data/<boat-number>.json` in S3, capped by `HistoryLimit`.
- Serve the static dashboard and its data over HTTPS through CloudFront. CloudFront accesses a private S3 origin; the site reads the data object through the same distribution. No API Gateway, database, NAT gateway, or always-on compute is needed.
- Select a boat in the dashboard with the `nr` query parameter, for example `/?nr=29996`.
- Use CloudWatch logs and a Lambda error alarm; give the Lambda role access only to the readings prefix and its own logs.
- Deploy infrastructure from this `deployment` directory with Terraform (`main.tf`, `variables.tf`, `outputs.tf`, and `versions.tf`), then upload the static site from `../site` to S3 and invalidate CloudFront with the AWS CLI. The exact commands are in [README.md](../README.md). The default region is Europe (Ireland).

## Assumptions and open points

- The reference page is publicly fetchable without login and exposes the timestamp and magnetic heading/speed in server-rendered HTML. The parser targets those labels.
- The cost estimate assumes one boat and low website traffic. Collection and S3 request/storage costs scale with the number of configured boats.
- Add every boat to the `BoatNumbers` parameter to collect it. The dashboard's `nr` selects which configured boat's data to display; it does not start an on-demand scan.
- `HistoryLimit` defaults to 1,000 distinct samples per boat. Identical consecutive values with the same position timestamp are not duplicated.
- If Sailaway2 changes its page markup, or requires an authenticated session/client-side browser rendering, revisit the parser, scanning approach, and cost estimate.
- A custom domain is optional and has additional registration/DNS charges.

## Indicative monthly cost

Estimate is in USD, before taxes and optional domain costs. It is an order-of-magnitude estimate, not a quote; check the [AWS Pricing Calculator](https://calculator.aws/) before deployment.

| Service | Usage assumption | Estimate |
| --- | --- | ---: |
| EventBridge Scheduler | 4,320 invocations/month; within the published 14 million/month free tier | $0 |
| Lambda | 256 MB, typically 1–10 seconds per boat scan; below the published monthly free-tier allowance for one boat | $0 with free usage; about $0.02–$0.18 compute without it |
| S3 | Small site/history objects and roughly 4,320 list/read/write scans per boat | Less than $0.05 per boat |
| CloudFront | Low traffic; within the published 1 TB transfer and 10 million request free tier | $0 |
| CloudWatch | Small log volume | Less than $0.05 |

For one boat, expected total is approximately **$0–$0.10/month** while the relevant free allowances are available. Without Lambda free usage, typical short scans would be about **$0.05–$0.30/month**; scans near the configured 60-second timeout could cost more. Additional boats increase Lambda duration and S3 requests/storage. Browser-based scanning, higher traffic, longer retention, or changes in AWS pricing can increase the estimate.

Pricing references: [Lambda](https://aws.amazon.com/lambda/pricing/), [EventBridge Scheduler](https://aws.amazon.com/eventbridge/pricing/), [S3](https://aws.amazon.com/s3/pricing/), and [CloudFront](https://aws.amazon.com/cloudfront/pricing/pay-as-you-go/).
