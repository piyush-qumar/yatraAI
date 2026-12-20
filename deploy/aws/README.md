# AWS test deployment (torn down)

Yatra AI was deployed to AWS (Mumbai, `ap-south-1`) as a test, to learn a cloud deployment
end to end, then torn down so it wouldn't keep costing money. Nothing here is running. These
files describe that setup so it can be rebuilt.

```
Browser
  ├─ Amplify Hosting ............ React build (HTTPS, CDN)
  ├─ EC2 t3.large ............... nginx :443 → node-api :9090 → ai-service :8000 → Ollama :11434
  │    (docker compose)            MongoDB in a container, never public
  │    └─ nightly cron: mongodump → S3 (instance role, no keys on the box)
  └─ API Gateway POST /feedback (stage dev, CORS) → Lambda (Python) → DynamoDB yatra-feedback
```

| Piece | File | Notes |
|---|---|---|
| EC2 runs the same Compose stack as a laptop | [`../../docker-compose.yml`](../../docker-compose.yml) | Ollama on CPU there: answers took 3–5 s instead of ~1 s. A t3.medium (4 GB) ran out of memory; t3.large (8 GB) fits |
| nginx, the only public port | [`ec2/nginx-yatra.conf`](ec2/nginx-yatra.conf) | Security group: 443 and 80 open, 22 from one IP; 8000, 9090 and 27017 never public |
| Nightly backup to S3 | [`ec2/mongo-backup.sh`](ec2/mongo-backup.sh) | The instance role allows `s3:PutObject` on `backups/*` only ([`iam/ec2-backup-policy.json`](iam/ec2-backup-policy.json)) |
| Answer feedback | [`feedback_lambda/handler.py`](feedback_lambda/handler.py) | Tiny, bursty writes that keep working while EC2 is stopped; free tier. The role may only `PutItem` on that one table ([`iam/feedback-lambda-policy.json`](iam/feedback-lambda-policy.json)) |
| Frontend | `frontend/` built with `VITE_API_URL` and `VITE_FEEDBACK_URL` | Deployed to Amplify by hand from a zip |

**Why not EKS or ECS?** One user and three containers: a managed control plane costs more than the
instance. Kubernetes is practised locally instead ([`../../k8s/`](../../k8s/)).

**Why not run the model on Lambda?** Cold starts, a 15-minute limit and no GPU; the model needs a
long-running process with 2–3 GB loaded.

**Two things that broke:**
1. CORS on the feedback POST. Enabling CORS in the console was not enough until the API was
   redeployed to its stage, and with proxy integration the Lambda has to return
   `Access-Control-Allow-Origin` itself (it does, in `response()`).
2. `AccessDeniedException` on `PutItem`: the execution role had no DynamoDB permission. Fixed with
   the inline policy above, scoped to the table's ARN rather than `dynamodb:*`.

## The feedback Lambda

```bash
cd deploy/aws/feedback_lambda && pytest -q        # no AWS needed: the table is faked
zip function.zip handler.py                       # runtime python3.12, handler handler.lambda_handler
```

Environment: `TABLE_NAME=yatra-feedback`, `ALLOWED_ORIGIN=<the Amplify URL>`. The table's partition
key is `id` (string).
