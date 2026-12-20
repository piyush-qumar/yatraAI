# Running Yatra AI on Kubernetes (Minikube)

The same images as `docker compose`, on a local cluster: three `node-api` replicas, one
`ai-service`, MongoDB, with Ollama left on the host for the Mac GPU.

| Object | Setting | Why |
|---|---|---|
| `node-api` Deployment, 3 replicas | Readiness and liveness on `/api/health`; an init container waits for MongoDB | Stateless, so it scales apart from the AI service. Without the wait, every replica crashed once on a cold start (`ECONNREFUSED` to `mongo:27017`) |
| `ai-service` Deployment, 1 replica, 1.5 GiB limit | Startup, readiness and liveness probes on `/api/health` | It loads the embedding model and Chroma on start; no traffic until it answers |
| `chroma-data` PVC at `/data/chroma` | `strategy: Recreate` | The vector store survives restarts (it can also be rebuilt from MongoDB) |
| `mongo` Deployment + `mongo-data` PVC | Credentials from a Secret | MongoDB is the source of truth; deleting the pod keeps the data |
| ClusterIP Services `mongo`, `ai-service`, `node-api` | Stable DNS names | `node-api` calls `http://ai-service:8000` |
| `yatra-config` ConfigMap | Model, cutoff 0.75, service URLs | Config stays out of the images |

## Run it

```bash
OLLAMA_HOST=0.0.0.0 ollama serve                 # pods reach it at host.minikube.internal:11434
colima start --cpu 4 --memory 6
minikube start --driver=docker --cpus 2 --memory 3500

docker build -t yatra-ai-service:local ai-service
docker build -t yatra-backend:local backend
minikube image load yatra-ai-service:local       # nodes don't see the host's images
minikube image load yatra-backend:local          # (imagePullPolicy: Never)

kubectl apply -f k8s/00-namespace.yaml
kubectl -n yatra create secret generic mongo-credentials \
  --from-literal=MONGO_INITDB_ROOT_USERNAME=yatra \
  --from-literal=MONGO_INITDB_ROOT_PASSWORD="$PW" \
  --from-literal=MONGO_URI="mongodb://yatra:$PW@mongo:27017/yatra_ai?authSource=admin"
kubectl apply -f k8s/
kubectl -n yatra get pods -w
kubectl -n yatra exec deploy/node-api -- npm run seed
kubectl -n yatra port-forward svc/node-api 9090:9090   # the frontend's default API URL
```

## Things to try

```bash
kubectl -n yatra scale deploy/node-api --replicas=5           # the AI service stays at 1
kubectl -n yatra delete pod -l app=mongo                      # data is still there afterwards
kubectl -n yatra rollout restart deploy/ai-service            # no 502s: readiness gates traffic
kubectl -n yatra rollout undo deploy/node-api
kubectl -n yatra describe pod -l app=node-api                 # events and exit codes
kubectl -n yatra logs deploy/node-api --previous              # the crash before a restart
```

`minikube delete && colima stop` frees the memory afterwards.

## Checked on 21 Dec 2026 (Minikube on Colima, M-series Mac)

All three Deployments rolled out; `npm run seed` loaded 10 destinations and `POST /api/ai/reindex` indexed 10 of 10; an off-topic question came back refused without reaching the model; `node-api` scaled from 3 to 5 while `ai-service` stayed at 1; deleting the MongoDB pod kept all 10 destinations; restarting `ai-service` rolled out with the readiness probe gating traffic.
