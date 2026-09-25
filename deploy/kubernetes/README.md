# Kubernetes deployment

Run commands from the `tichu-web` repository root. The sibling `../tichu`
repository is required when building the backend image. The base deploys two
frontend and backend replicas plus one Redis StatefulSet with a 2 GiB persistent
volume. No live cluster is changed by building or rendering these files.

## Build and publish

Choose an immutable release tag and registry accessible to the cluster:

```sh
docker build -f backend/Dockerfile -t registry.example.com/tichu-backend:v1 ..
docker build -f frontend/Dockerfile -t registry.example.com/tichu-frontend:v1 ..
docker push registry.example.com/tichu-backend:v1
docker push registry.example.com/tichu-frontend:v1
```

Set `images[].newName` and `images[].newTag` in `kustomization.yaml` to these
image names and tags. For private registries, add `imagePullSecrets` to both
Deployment pod specs. For kind/minikube, build with the default
`tichu-backend:local` and `tichu-frontend:local` tags, then load both images into
the cluster with its image-loading command; no registry push is needed.

The frontend uses same-origin `/api` requests. Nginx proxies these to the backend
Service, including when multiple pods serve requests. No per-environment
JavaScript rebuild is needed for the public hostname. Keep Service names
`frontend`, `backend`, and `redis` unchanged unless updating their references.

## Configure and apply

A cluster with a default dynamic StorageClass is required. Otherwise add an
appropriate `storageClassName` to Redis's volume claim template. A network policy
capable CNI is required to enforce Redis's backend-only ingress policy; Redis is
not exposed outside the cluster. If the cluster cannot enforce NetworkPolicy,
use a protected managed Redis endpoint instead of an unauthenticated shared
cluster instance. For managed Redis, remove `redis.yaml` from the resources and
put its authenticated `TICHU_REDIS_URL` in the `tichu-secrets` Secret instead of
the ConfigMap (Secret settings override ConfigMap settings).

Create the namespace and a signing secret once. Preserve this secret across
releases so existing player tokens remain valid:

```sh
kubectl apply -f deploy/kubernetes/namespace.yaml
umask 077
secret_file=$(mktemp)
printf 'TICHU_JWT_SECRET=%s\n' "$(openssl rand -hex 32)" > "$secret_file"
kubectl -n tichu create secret generic tichu-secrets --from-env-file="$secret_file"
rm "$secret_file"
kubectl kustomize deploy/kubernetes
kubectl apply -k deploy/kubernetes
kubectl -n tichu rollout status statefulset/redis
kubectl -n tichu rollout status deployment/backend
kubectl -n tichu rollout status deployment/frontend
kubectl -n tichu port-forward service/frontend 8080:80
```

Open `http://localhost:8080`. Do not recreate or rotate the JWT secret on every
upgrade. `/health` checks backend liveness, `/ready` checks its Redis connection,
and `/healthz` checks Nginx. Redis startup gets up to ten minutes to replay its
append-only log; readiness keeps requests away from unavailable backend pods.

For public access, customize `ingress.example.yaml` with your hostname,
IngressClass and existing TLS certificate Secret, then apply it separately:

```sh
kubectl apply -f deploy/kubernetes/ingress.example.yaml
```

The example requires an installed ingress controller and a valid certificate;
it does not provision DNS or certificates. Set `TICHU_PUBLIC_BASE_URL` in the
ConfigMap literals to the public HTTPS origin as well. Only the frontend needs
to be publicly exposed. Browser invitations use the current browser origin.

## Operations

Backend replicas share game state through Redis; no sticky sessions are needed.
Scale them using `kubectl -n tichu scale deployment/backend --replicas=3`.
Only Redis storage supports multiple backend replicas. Concurrent game actions
are atomically checked; a conflicting action gets HTTP 409 and can be retried
after refreshing. Readiness failures do not restart otherwise healthy backends.

Redis's AOF and PVC survive pod replacement. This is a single Redis instance,
not an HA cluster. Every-second fsync can lose the last second of writes after
host failure. Back up the volume, monitor capacity and memory, and use a managed
Redis service if automatic failover is needed. Games do not expire yet. Do not
scale this standalone Redis StatefulSet above one replica.

Deleting the namespace deletes its PVC and may destroy the disk depending on
the StorageClass reclaim policy. Deleting a StatefulSet normally retains its
PVC. Take a backup before destructive operations. Tokens still expire after
12 hours; persistence does not add account-based recovery.

Apply new image tags with `kubectl apply -k deploy/kubernetes`; roll back a
compatible release with `kubectl -n tichu rollout undo deployment/backend` and
the equivalent frontend command. Saved JSON has schema version 1. Engine state
schema changes require a planned migration before mixing incompatible versions.
Keep image tags immutable and test upgrades against a copy of persisted data.
