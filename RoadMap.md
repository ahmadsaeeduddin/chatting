# 7-Day DevOps & Real-Time Streaming Preparation Plan

**Goal:** Be ready to contribute to a production engineering project for a major sports streaming company, explain architectural decisions, diagnose failures independently, and demonstrate practical DevOps skills.

**Assumed schedule:** 4–6 focused hours per day. Scale the optional tasks down if time is limited. The client's actual stack and whether the project concerns video delivery or event processing are not confirmed. CI/CD, Kubernetes and data streaming are the core priorities; Day 7 covers video delivery separately.

## The project: Live Sports Engineering Lab

Build one system throughout the week rather than seven disconnected tutorials. Use simulated football events and a synthetic silent video feed. No client data, licenses, paid cloud infrastructure or production credentials are needed.

```mermaid
flowchart TD
    A[Match event simulator] --> K[Kafka: match-events]
    K --> W[Python consumer]
    W --> P[(PostgreSQL: events and match state)]
    W --> R[Redis Pub/Sub: live notifications]
    P --> API[FastAPI: REST and WebSockets]
    R --> API
    API --> UI[Minimal live scores dashboard]
    NG[Nginx reverse proxy] --> API
    API --> M[Prometheus and Grafana]
    W --> M
    CI[GitHub Actions] --> REG[Container registry]
    REG --> K8[Kubernetes: application workloads]
    V[Synthetic video feed] --> F[FFmpeg HLS packaging]
    F --> O[HTTP origin]
    O --> PL[Video player]
```

### Stack

- Python, FastAPI, pytest, a minimal HTML/JS dashboard (React only if you have spare time).
- Docker, Docker Compose, Nginx, PostgreSQL, Redis.
- GitHub Actions, GitHub Container Registry (GHCR), Git.
- Minikube, kubectl, Helm (optional practice).
- Apache Kafka, confluent-kafka Python client.
- Prometheus, Grafana, k6, FFmpeg and an HLS-capable player.

Keep the UI basic. Infrastructure reliability and troubleshooting matter more than frontend polish.

### Before starting (30–45 minutes)

- [ ] Set up Linux, macOS or WSL2; install Git, Python, Docker with Compose v2, curl, kubectl, Minikube and a compatible container driver.
- [ ] Create a GitHub repository named `sports-streaming-lab` and a local Python virtual environment.
- [ ] Check `docker version`, `docker compose version`, `git --version`, `python --version`, `kubectl version --client` and `minikube version`.
- [ ] Reserve a working target of roughly 8 GB free RAM where possible. If constrained, stop the cluster while running Compose and start only required services.
- [ ] Pin known-working image and dependency versions, keep credentials in ignored local configuration or a secret store, never check real tokens into Git.
- [ ] Create `docs/incidents/`, `docs/architecture.md` and `docs/runbook.md`. Use one branch per failure lab so you can restore a known-good state.

Suggested repository layout (grow it over the week):

```text
sports-streaming-lab/
  api/
  simulator/
  consumer/
  dashboard/
  tests/
  infra/
    compose.yaml
    nginx/
    k8s/
    monitoring/
  .github/workflows/
  loadtests/
  video/
  scripts/
  docs/
    incidents/
    architecture.md
    runbook.md
  README.md
  .env.example
  .gitignore
```

## Daily learning method (non-negotiable)

1. **Learn (60–90 min):** Read or watch selected resources. Draw the system and explain each component in your own words.
2. **Build (90–120 min):** Implement the happy path and save a baseline.
3. **Break (60–90 min):** Introduce failures deliberately, one at a time, in a disposable local environment. Predict the symptom first.
4. **Diagnose and repair (45–75 min):** Gather evidence, isolate causes, recover and rerun the test. Do not blindly restart everything or paste a fix before understanding it.
5. **Record (15–30 min):** Commit the working version, a regression check, and a brief incident report.

For every lab, record:

```markdown
# Incident: <short title>
- Expected behaviour:
- Fault injected:
- Observed impact and time detected:
- Evidence (commands, logs, metrics):
- Hypothesis and test:
- Root cause:
- Immediate mitigation:
- Permanent fix:
- Recovery verification and time to recover:
- How to prevent or detect recurrence:
```

Give yourself 10–15 minutes to investigate independently before consulting the hints in the tables. All faults and load tests below are restricted to your own lab. Use bounded tests and never target client systems.

---

## Day 1 | Docker, Linux and Networking

**Objective:** Run a multi-service backend and be able to troubleshoot containers and connectivity.

### What to learn

- [ ] Linux processes, signals, exit codes, files, permissions, environment variables, disk and memory.
- [ ] TCP vs UDP, IP, ports, DNS, HTTP status codes, TLS basics, reverse proxy vs load balancer.
- [ ] Container vs VM; image layers, build context, cache, tags, entrypoint and CMD.
- [ ] Docker bridge networks, host port vs container port, service DNS, volumes and health checks.
- [ ] Compose service dependencies, retries, graceful shutdown, non-root containers and multi-stage builds.

### Learn from

| Resource | Focus |
|---|---|
| [Docker 101](https://www.docker.com/101-tutorial/) | Container and image basics; skim familiar material |
| [Docker Compose Quickstart](https://docs.docker.com/compose/gettingstarted/) | Multi-container implementation |
| [Docker Compose Networking](https://docs.docker.com/compose/how-tos/networking) | DNS, port mappings and debugging |
| [Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) | Building lean production images |
| [Nginx proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) | Reverse proxy configuration |

### Hands-on build

- [ ] Create FastAPI endpoints: `GET /health/live` (process alive), `GET /health/ready` (required dependencies reachable), `GET /version` and `GET /matches/{id}/score`.
- [ ] Store and retrieve a sample score from Redis. Add PostgreSQL and a named volume, then create a simple matches table and insert a sample row.
- [ ] Build the API using a multi-stage Dockerfile, a non-root runtime user and a .dockerignore. Add simple tests.
- [ ] Define Compose services: api, redis, postgres and nginx. Expose the app through Nginx on localhost; avoid publicly exposing database ports.
- [ ] Use Compose service names for connections (e.g. redis:6379), environment variables for configuration, and retry dependencies on startup.
- [ ] Compare image sizes and cold start time before and after optimizing the Dockerfile.

### Break and solve

| Inject the fault | Expected symptom | Inspect first / recovery goal |
|---|---|---|
| Set REDIS_HOST=localhost in the API container | Connection refused or readiness failure | Check config, DNS and network; restore service hostname |
| Start another process on the published API/proxy port | Port binding failure | Find the owning process with ss/lsof or Docker; resolve the conflict |
| Stop Redis while API runs | API process alive but dependency calls fail | Compare liveness and readiness; return controlled errors, recover when Redis returns |
| Use the wrong Nginx upstream port | HTTP 502 | Check Nginx logs and upstream from its network; correct target |
| Recreate PostgreSQL container without deleting its volume | Data should survive | Inspect mounts; verify persistent data, then use a separate throwaway volume to contrast ephemeral storage |

### Debugging toolbox

```bash
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 api nginx
docker inspect <container>
docker network inspect <network>
docker compose exec api python -c "import socket; print(socket.getaddrinfo('redis', 6379))"
curl -i http://localhost:8080/health/ready
docker stats --no-stream
```

**Pass criteria:** All services start from a clean checkout with documented setup, database data survives a container recreation, and you can distinguish a DNS error, refused connection, HTTP 502 and readiness failure.

**Explain without notes:** Why is localhost wrong between containers? Why does a container exiting differ from an application returning 500? Why do we need volumes?

---

## Day 2 | CI/CD, Registries and Safe Releases

**Objective:** Build repeatable delivery and prevent bad code from being released.

### What to learn

- [ ] CI vs continuous delivery vs continuous deployment.
- [ ] Workflow triggers, jobs, steps, runners, artifacts, caching and job dependencies.
- [ ] Pull-request validation, environment gates, secrets, minimal permissions, token scope.
- [ ] Immutable image tags and digests, image registry authentication and promotion of the same artifact.
- [ ] Unit, integration and smoke testing; rolling, blue-green and canary deployment concepts.
- [ ] Rollback of app versions vs database schema changes.

### Learn from

| Resource | Focus |
|---|---|
| [GitHub Actions Quickstart](https://docs.github.com/en/actions/get-started/quickstart) | Create first workflow |
| [GitHub Actions workflow concepts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflows) | Runners, events and jobs |
| [Publishing Docker images](https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images) | Build and push images to GHCR |

### Hands-on build

- [ ] Create a PR workflow: checkout → install pinned dependencies → lint → pytest → build Docker image → integration smoke test.
- [ ] Main-branch workflow: dependent build/test jobs → push image to GHCR tagged with commit SHA → record image digest → pull/test that image in disposable staging.
- [ ] Configure least-privilege registry permission for publishing. Keep publishing out of untrusted PR workflows.
- [ ] Write `scripts/smoke.sh` to poll readiness with a finite timeout, then exercise a score endpoint.
- [ ] Write a local deployment script that pulls a selected image, restarts the API and runs smoke tests. Keep the last good image tag/digest and implement rollback (not rebuilding old source).
- [ ] Create releases v1 and v2. Use CI's isolated runner as temporary staging today; deploy locally from the registry yourself. Hosted runners cannot directly access your localhost or Minikube. Day 4 will exercise deployment automation against a disposable cluster.

### Break and solve

| Inject the fault | Expected symptom | Inspect first / recovery goal |
|---|---|---|
| Failing pytest assertion on a PR | CI fails; no release | Inspect failed job/step and fix actual logic; ensure publishing is gated |
| Use an invalid dependency version | Install/build failure | Read dependency resolver logs; restore compatible pin |
| Remove package write permission on a test publishing workflow | Registry authentication/authorization failure | Inspect permissions, not secret values; restore only required scope |
| Build an otherwise valid image with a bad health endpoint | Build passes but smoke test fails | Observe container logs and status; prevent promotion or revert to v1 |
| Release a broken runtime config | Previously healthy service becomes unhealthy | Deploy last known-good image/config; validate v1 via /version |

**Pass criteria:** A green PR, a red PR that cannot release, a uniquely tagged registry image, and evidence of rollback to a previous healthy version. Record durations per pipeline stage.

**Explain without notes:** Why isn't a successful image build sufficient? What happens after merging a PR? Why should staging and production use the same image digest? Can rolling back the app revert database mutations?

---

## Day 3 | Kubernetes Fundamentals

**Objective:** Understand cluster reconciliation, service discovery and application debugging.

### What to learn

- [ ] Control plane: API server, etcd, scheduler and controllers; worker: kubelet, container runtime and networking.
- [ ] Cluster, Node, Namespace, Pod, ReplicaSet, Deployment and desired vs actual state.
- [ ] ClusterIP, NodePort, LoadBalancer and Ingress concepts; Service selectors, labels, endpoints and DNS.
- [ ] ConfigMap, Secret and environment injection (base64 encoding is not encryption).
- [ ] Readiness, liveness and startup probes; CPU/memory requests vs limits.
- [ ] How Kubernetes restarts, replaces and schedules unhealthy workloads.

### Learn from

| Resource | Focus |
|---|---|
| [Minikube setup](https://minikube.sigs.k8s.io/docs/start/) | Local cluster |
| [Learn Kubernetes Basics](https://kubernetes.io/docs/tutorials/kubernetes-basics/) | Deploy, expose, scale and update |
| [Debug Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/) | Troubleshooting |
| [Kubernetes documentation](https://kubernetes.io/docs/home/) | Search Services, probes, ConfigMaps and Secrets |

### Hands-on build

- [ ] Start Minikube with Docker driver (adapt CPU and RAM allocations to your machine). Confirm context; create namespace `sports-lab`.
- [ ] Create manifests for API and Redis, each with a Deployment and ClusterIP Service. Deploy PostgreSQL locally in-cluster using a simple StatefulSet and PVC, or omit DB-dependent tests until its setup is ready.
- [ ] Use the Day 2 image from GHCR (if private, use an image-pull secret; alternatively load a local image into Minikube and set its pull policy appropriately).
- [ ] Add ConfigMap, local dummy Secret, API resource requests/limits, readiness and liveness probes.
- [ ] Run two API replicas and expose the Service temporarily with port-forward. Add pod hostname to /version or a debug response.
- [ ] Test service discovery inside the cluster. Port-forward is only a debugging route; use in-cluster traffic to test load balancing across replicas.

### Break and solve

| Inject the fault | Expected symptom | Inspect first / recovery goal |
|---|---|---|
| Set a nonexistent image tag | ImagePullBackOff | Describe pod and inspect pull events, tag and access |
| Change entrypoint to immediately exit | CrashLoopBackOff | Examine previous container logs and exit code; fix command |
| Set CPU request larger than available node capacity | Pending | Check scheduling events and requested resources |
| Change Service selector so no pods match | No usable endpoints; connection failure | Inspect labels and EndpointSlices; restore matching selector |
| Delete one of two API pods | Deployment creates replacement | Watch pod state and test remaining endpoint continuity |
| Set readiness path to a nonexistent route | Running but not Ready | Inspect probe events; restore path and distinguish from liveness |

### Debugging toolbox

```bash
minikube start --driver=docker
kubectl config current-context
kubectl create namespace sports-lab
kubectl -n sports-lab apply -f infra/k8s/
kubectl -n sports-lab get deployments,pods,svc,endpointslices -o wide
kubectl -n sports-lab describe pod <pod>
kubectl -n sports-lab logs <pod> --previous
kubectl -n sports-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n sports-lab port-forward svc/api 8080:8000
```

Adapt the service port to your manifest. Use a separate terminal for port-forward.

**Pass criteria:** API is reachable with two ready replicas. You can reproduce and fix ImagePullBackOff, CrashLoopBackOff, Pending and a service selector mismatch without restarting the cluster.

**Explain without notes:** What exactly happens after kubectl apply? Why does deleting a pod not permanently remove a Deployment-managed workload? How does a Service find its pods?

---

## Day 4 | Kubernetes Reliability, Scaling and Deployment

**Objective:** Safely operate and update services under load.

### What to learn

- [ ] Rolling updates, maxSurge/maxUnavailable, rollout history and progress deadlines.
- [ ] Horizontal Pod Autoscaler (HPA), metrics-server, requests, CPU throttling and OOM termination.
- [ ] StatefulSet, PVC, storage class, graceful shutdown and persistent state.
- [ ] Ingress controller and routing; TLS termination; basic RBAC and kubeconfig.
- [ ] Helm charts, values, upgrades and rollback concepts (optional if short on time).
- [ ] Difference between application replicas, node scaling and actual high availability.

### Learn from

| Resource | Focus |
|---|---|
| [Kubernetes Basics](https://kubernetes.io/docs/tutorials/kubernetes-basics/) | Scaling and rolling updates |
| [HPA Walkthrough](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/) | Autoscaling, requests and metrics prerequisites |
| [Kubernetes documentation](https://kubernetes.io/docs/home/) | Deployments, StatefulSets, storage and Ingress |
| [Helm documentation](https://helm.sh/docs/) | Package and configure applications |

### Hands-on build

- [ ] Enable Minikube metrics-server; verify kubectl top works before using an HPA.
- [ ] Set HPA min=2, max=4 replicas, with a CPU utilization target (e.g. 60%) and actual resource requests. Configure a lab-only bounded CPU workload for scaling tests.
- [ ] Add an Ingress controller supported by your local cluster, or use an in-cluster Nginx reverse proxy if it is unavailable.
- [ ] Configure rolling update with maxUnavailable=0 and maxSurge=1, readiness checks and sufficient spare capacity.
- [ ] Deploy v2 by digest or immutable tag. Run health checks while traffic continues, then practice `kubectl rollout undo`.
- [ ] Complete PostgreSQL StatefulSet/PVC setup and test data persistence after deleting the pod.
- [ ] Create `scripts/deploy-k8s.sh`: accept a selected image, update Deployment, wait for rollout, smoke test, rollback on failure. Optional: run this in a temporary CI cluster (kind or Minikube configured on an isolated trusted runner) and run in-cluster smoke tests. Do not expose your personal cluster or run untrusted code on a privileged self-hosted runner.

### Break and solve

| Inject the fault | Expected symptom | Inspect first / recovery goal |
|---|---|---|
| Deploy v2 with broken readiness | Rollout stalls, old replicas should remain ready if capacity permits | Watch rollout and events; undo failed update |
| Generate bounded CPU load | HPA should scale if metrics and capacity permit | Watch CPU, HPA targets, pod count and response latency |
| Remove CPU requests from a test Deployment | CPU-utilization HPA may show unknown metric | Check HPA conditions and restore requests |
| Set memory limit too low and trigger controlled allocation | OOMKilled and possible restart | Inspect previous state and memory usage; fix app or limit |
| Change Ingress path or service port | Routing failure | Compare Ingress rule, controller logs, Service port and endpoints |
| Restart PostgreSQL pod | Short unavailability; data should survive | Verify PVC and database rows afterward |

```bash
minikube addons enable metrics-server
kubectl -n sports-lab top pods
kubectl -n sports-lab get hpa -w
kubectl -n sports-lab rollout status deploy/api --timeout=120s
kubectl -n sports-lab rollout history deploy/api
kubectl -n sports-lab rollout undo deploy/api
kubectl -n sports-lab get pvc
```

**Pass criteria:** Record a rolling update, rollback, autoscaling attempt with measured CPU and replicas, and persistent database data. If scaling cannot occur due to laptop capacity, document the scheduler/HPA evidence rather than claiming success.

**Explain without notes:** When is a new replica actually ready for users? What happens when load exceeds node capacity? Why is a single-node local cluster not production-high-availability?

---

## Day 5 | Kafka and Real-Time Event Streaming

**Objective:** Build a resilient event processing pipeline, including replay and deduplication.

### What to learn

- [ ] Kafka brokers, topics, partitions, records, keys, retention and offsets.
- [ ] Producers, acknowledgements, consumer groups, rebalances and lag.
- [ ] Per-partition ordering, at-most-once, at-least-once and limits of exactly-once guarantees across external systems.
- [ ] Idempotency, retry policies, dead-letter topics, event timestamps, schema evolution and backpressure.
- [ ] Kafka vs Redis Pub/Sub vs task queues; Kinesis overview; when Flink/Spark are useful.

### Learn from

| Resource | Focus |
|---|---|
| [Apache Kafka Quickstart](https://kafka.apache.org/quickstart/) | Run a broker, create topic, produce/consume |
| [Confluent Python Kafka client](https://docs.confluent.io/kafka-clients/python/current/index.html) | Producer, consumer, commits |
| [Confluent Developer](https://developer.confluent.io/) | Kafka fundamentals and consumer groups |

### Hands-on build

Run these services in Docker Compose first. This avoids mixing new Kafka networking issues with Kubernetes at the same time. If you have sufficient RAM and time, migrate the broker later using a supported local Kafka deployment (not a production cluster).

- [ ] Add single-node Kafka in KRaft mode following the quickstart. Configure advertised listeners for the actual client network; if both host and container clients are needed, use separate listener addresses.
- [ ] Create `match-events` with 3 partitions and `match-events-dlq`. Use replication factor 1 only for this local lab.
- [ ] Write a Python simulator sending 20 events/sec for several fictional matches. Use match_id as the key, unique event_id, event_type, team, sequence and timestamp.
- [ ] Write a Python consumer that validates events and stores them in PostgreSQL. Add a unique constraint on event_id. In the same database transaction, insert a new event and update the derived match score only if that insertion succeeded.
- [ ] Commit Kafka offsets only after the database transaction succeeds. Disable automatic offset commit for this lab.
- [ ] After persistence, publish a notification through Redis Pub/Sub. Because Pub/Sub is ephemeral and publication is not atomic with the DB transaction, make the dashboard recover by fetching a fresh DB-backed snapshot at reconnect and periodically. Discuss transactional outbox as a future improvement.
- [ ] FastAPI exposes WebSockets and a DB-backed score snapshot; a minimal dashboard renders live data. Test with two browser tabs and multiple API replicas when ready.
- [ ] Add a bounded retry policy for transient failures. Send malformed events to a DLQ with a reason; advance the original offset only after acknowledged DLQ publication. Do not skip transient database failures.

### Break and solve

| Inject the fault | Expected symptom | Inspect first / recovery goal |
|---|---|---|
| Stop consumer for 30–60 seconds while producing | Lag grows | Inspect consumer group offsets; restart and measure catch-up |
| Crash after DB commit but before Kafka commit using a test failpoint | Event is replayed | Verify unique constraint prevents double-counting; commit on successful retry |
| Send same event_id twice | Duplicate delivery possible | Compare event table count and score; only count it once |
| Send malformed payload | Validation failure; potential poison message loop | Inspect DLQ and reason; verify valid subsequent records continue |
| Set wrong advertised listener or broker address | Connection/metadata errors | Check DNS, client reachability and broker listener config |
| Add a second consumer with same group.id | Partitions rebalance | Observe assigned partitions and lag; compare with a different group.id |
| Disconnect dashboard or restart Redis | Notifications missed | Reconnect and fetch authoritative snapshot; verify scores converge |

### Debugging toolbox

Use the Kafka scripts inside the chosen Kafka image (paths depend on the image; use its quickstart). Example commands with a reachable broker:

```bash
kafka-topics.sh --bootstrap-server kafka:9092 --describe --topic match-events
kafka-consumer-groups.sh --bootstrap-server kafka:9092 --describe --group scores
kafka-console-consumer.sh --bootstrap-server kafka:9092 --topic match-events-dlq --from-beginning
docker compose logs --tail=100 consumer kafka
```

**Pass criteria:** Publish at least 1,000 simulated valid events with duplicates, stop and restart the consumer, then reconcile unique valid events against database count and score. Track lag and catch-up time. The DLQ records invalid events and reconnecting clients recover the correct snapshot.

**Explain without notes:** Why is ordering not guaranteed across partitions? What causes consumer lag? What happens if a consumer crashes after DB commit? Why is Kafka not a video CDN?

---

## Day 6 | Observability, Load Testing and Incident Response

**Objective:** Measure system limits and identify bottlenecks from evidence rather than intuition.

### What to learn

- [ ] Logs vs metrics vs traces, correlation IDs, structured logs and metric cardinality.
- [ ] Throughput, p50/p95/p99 latency, error rate, latency budgets, availability, SLI/SLO/SLA.
- [ ] Counters, gauges, histograms, Prometheus scraping and PromQL.
- [ ] Load testing, ramp-up, spike testing, saturation and bottleneck isolation.
- [ ] Timeouts, backoff with jitter, bounded retries, circuit breakers, caching and graceful degradation.
- [ ] Distributed tracing with OpenTelemetry concepts, plus alerting and incident runbooks.

### Learn from

| Resource | Focus |
|---|---|
| [Prometheus overview](https://prometheus.io/docs/introduction/overview/) | Metrics and monitoring model |
| [Prometheus Python client](https://prometheus.github.io/client_python/) | Instrumentation |
| [Grafana documentation](https://grafana.com/docs/grafana/latest/) | Dashboards and alerting |
| [k6: first test](https://grafana.com/docs/k6/latest/get-started/write-your-first-test/) | Load scripts and thresholds |
| [OpenTelemetry documentation](https://opentelemetry.io/docs/) | Trace and context concepts |

### Hands-on build

- [ ] Add Prometheus counters/histograms for API requests, failures, latency and consumer processing; gauges for active connections and consumer lag. Keep event IDs out of metric labels; put them in logs.
- [ ] Expose /metrics and configure Prometheus targets. If running multiple API replicas, scrape each replica individually instead of round-robin scraping a Service.
- [ ] Build Grafana dashboard showing RPS, error %, p95 latency, consumer lag, processing rate and active WebSockets. Record CPU/memory via Docker stats or Kubernetes metrics as appropriate.
- [ ] Add alerts for elevated error rate, missing scrape target and backlog sustained over a defined interval. Test their transitions.
- [ ] Use k6 to run a baseline, ramp test and short spike (e.g. 10 → 25 → 50 virtual users, 30–60 seconds per stage). Use only localhost or your lab's exposed service and stop if the machine becomes unstable.
- [ ] Establish lab targets before testing, e.g. p95 API latency below 300 ms and failed requests below 1% at 25 VUs. These are practice SLOs, not client requirements.
- [ ] Compare baseline, degradation and recovery. Run the complete streaming stack in Compose, plus repeat app scaling benchmarks in Kubernetes if time permits. Do not confuse the two sets of results.

### Break and solve

| Inject the fault | Expected symptom | Inspect first / recovery goal |
|---|---|---|
| Introduce 500 ms artificial delay in a lab endpoint | Higher p95/p99; possible timeout | Correlate latency histogram and logs; remove delay and verify recovery |
| Pause consumer for one minute | Growing lag, stagnant live score | Confirm producer continues, alert fires, restart and measure catch-up |
| Stop PostgreSQL briefly | Score API degrades, consumer retries | Verify bounded timeouts and retries; resume without duplicate counts |
| Set excessive logging or slow DB query in a lab branch | Throughput drops under load | Inspect resource usage/query timing; remove overhead or optimize query |
| Break Prometheus scrape target | Metrics disappear or up=0 | Check targets and alert; restore scrape config |
| Kill a healthy replica while load testing | Temporary capacity loss; possible errors | Measure actual impact and recovery; verify clients reconnect |

Example PromQL (adapt names/labels to your instrumentation):

```promql
sum(rate(http_requests_total[1m]))
sum(rate(http_requests_total{status=~"5.."}[1m])) /
  sum(rate(http_requests_total[1m]))
histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[1m])))
up
```

Record a benchmark table:

| Run | VUs | RPS | P95 (ms) | Error % | Peak lag | CPU/RAM | Recovery time |
|---|---:|---:|---:|---:|---:|---|---|
| Baseline |  |  |  |  |  |  |  |
| Spike |  |  |  |  |  |  |  |
| Fault injection |  |  |  |  |  |  |  |
| After recovery |  |  |  |  |  |  |  |

**Pass criteria:** Produce a working dashboard, a firing/recovering alert, at least three measured load runs and an incident report that demonstrates a root cause, mitigation and verified recovery. Report real results, not estimated capacity.

**Explain without notes:** Why can 99th-percentile latency be poor while average latency is acceptable? How do you determine whether Kafka, CPU, DB or network is the bottleneck? How do retries worsen outages?

---

## Day 7 | Video Streaming Architecture + Final Engineering Drill

**Objective:** Understand how video delivery differs from sports-event streaming. Demonstrate the complete system and recover from a simulated incident.

### What to learn

- [ ] Capture → ingest → encode/transcode → package → origin → CDN → player.
- [ ] RTMP and SRT (ingest), HLS and MPEG-DASH (HTTP delivery), WebRTC (interactive low-latency use).
- [ ] Codecs vs container formats, keyframes/GOP, manifests, segments, bitrates and adaptive bitrate (ABR).
- [ ] Live latency, segment length, buffering, CDN caching, origin protection and stream health.
- [ ] Sports-streaming considerations: traffic spikes, regional redundancy, viewer authorization, rights/DRM and geo controls at a conceptual level.

### Learn from

| Resource | Focus |
|---|---|
| [HTTP Live Streaming (Apple)](https://developer.apple.com/documentation/HTTP-Live-Streaming) | HLS pipeline and adaptive delivery |
| [FFmpeg formats documentation](https://www.ffmpeg.org/ffmpeg-formats.html) | HLS muxer, segmentation and variants |
| [FFmpeg documentation](https://ffmpeg.org/documentation.html) | Encoding and transcoding |
| [hls.js](https://github.com/video-dev/hls.js) | Browser HLS playback |

### Hands-on build: separate local video lab

- [ ] Generate a synthetic test pattern with FFmpeg. Do not use protected match footage or any soundtrack.
- [ ] Encode into HLS, serve from a local HTTP origin, and play in VLC or a local hls.js test page.
- [ ] Inspect the .m3u8 playlist, sequence numbers, segment durations, keyframes and HTTP requests.
- [ ] Optionally generate two renditions (e.g. 360p and 720p) and a master playlist. Ensure aligned keyframes and verify the player can switch variants.
- [ ] Compare 2-second and 6-second HLS segments using otherwise similar settings. Observe startup time, playback buffer and approximate live latency; actual delay also depends on the player and delivery.
- [ ] Draw a production-oriented architecture with redundant ingest, redundant origin, CDN, load balancing, auth and monitoring. Explain which components the lab does not actually implement.

Example local lab command (requires an FFmpeg build with libx264):

```bash
mkdir -p video/hls
ffmpeg -re -f lavfi -i testsrc2=size=640x360:rate=25 \
  -t 180 -an -c:v libx264 -preset veryfast -pix_fmt yuv420p \
  -g 50 -keyint_min 50 -sc_threshold 0 \
  -f hls -hls_time 2 -hls_list_size 6 \
  -hls_segment_filename 'video/hls/seg_%05d.ts' video/hls/live.m3u8
```

In another terminal, start a local origin:

```bash
python -m http.server 8081 --bind 127.0.0.1 --directory video/hls
curl -i http://127.0.0.1:8081/live.m3u8
```

Open the local playlist URL in an HLS-compatible player after segments appear. The 180-second command is a finite test; playback eventually ends normally.

### Break and solve

| Inject the fault | Expected symptom | Inspect first / recovery goal |
|---|---|---|
| Stop FFmpeg while origin still runs | Manifest stops updating; live playback stalls or ends | Compare playlist updates, encoder logs and origin availability; restart and verify playback |
| Request a nonexistent segment | HTTP 404, buffering or playback error | Inspect player network requests and origin; verify paths and manifest consistency |
| Stop HTTP origin | Player cannot fetch playlists or segments | Test curl and player errors separately; restore origin |
| Misalign keyframe interval and desired segment duration | Actual segment lengths may differ | Inspect manifest and FFmpeg logs; align GOP to target duration |
| Use browser throttling on the local player | Buffering or lower bitrate if ABR was implemented | Inspect player selections/network; recover bandwidth and compare |

### Final 60–90 minute incident drill

Choose three faults (or have someone else choose without telling you which):

- Bad deployment combined with a readiness probe failure.
- Service DNS or selector error.
- Kafka consumer backlog or replay.
- Database dependency outage.
- Elevated API latency or missing metrics.
- Video origin outage or stalled encoder.

Treat each as a separate exercise: identify user impact → establish scope → gather logs and metrics → isolate root cause → mitigate → restore → verify → write incident timeline. Measure time to detect and time to recover. Keep faults reversible.

**Pass criteria:** Demonstrate a live event dashboard, CI/CD run, healthy Kubernetes deployment, rollback, observable Kafka recovery, a local HLS playback and at least three independently diagnosed final incidents. Explain the limitations of your local single-node setup.

---

## Final deliverables checklist

- [ ] GitHub repo with reproducible setup, architecture diagram and versioned code.
- [ ] Working Docker Compose lab, Kubernetes manifests and CI/CD workflow.
- [ ] Registry image tags/digests, automated test results and rollback evidence.
- [ ] Real-time match simulator, Kafka producer/consumer, idempotent persistence, DLQ and live dashboard.
- [ ] Health probes, resource requests/limits and HPA demonstration.
- [ ] Grafana screenshots, load-test script, measurements and alert evidence.
- [ ] Local HLS proof of concept and video failure observations.
- [ ] At least one incident write-up per day plus final incident drill.
- [ ] A short runbook covering symptoms, diagnostic commands, rollback and verification.
- [ ] A 10-minute demonstration and a clear explanation of what you would change for production.

## Rapid interview / project discussion questions

Answer these aloud, without notes:

1. Walk me through from a Git push to a production deployment. What prevents broken code reaching users?
2. How does Kubernetes know a pod is unhealthy? What happens when a node or pod fails?
3. A pod is Running but the endpoint is unreachable. What order do you investigate?
4. How do readiness, liveness and startup probes differ?
5. What will you do when a rollout fails? How do you handle non-backward-compatible database migrations?
6. How does Kafka partitioning affect ordering and scaling? How do offsets and consumer groups work?
7. A message is processed twice. How do you prevent a duplicate business effect?
8. A consumer group is falling behind. How do you distinguish a processing bottleneck from insufficient partition concurrency?
9. Traffic suddenly increases 10x. Which metrics and capacity constraints will you investigate first?
10. An API reports 200 but the dashboard is stale. How will you trace the event across components?
11. Why use a CDN for HLS instead of having every viewer pull directly from the origin?
12. What changes would you make for multi-region production, failover, security, monitoring and recovery?

## Ask Haider as soon as possible

- Are we working on video media delivery, real-time sports events/analytics, or another streaming-data pipeline?
- Which cloud, CI/CD tools, data brokers, languages, orchestration and monitoring tools are already in use?
- Are we building new systems, maintaining existing ones or integrating into their platform?
- What is our expected responsibility, access level and delivery timeline?
- What are the throughput, latency, availability, security and compliance expectations?

Adjust the emphasis when the client stack is confirmed. If time is cut short, finish Days 1–4 first, then the Kafka basics and one troubleshooting lab on Day 5. Video depth is conditional on the answer above.

## What comes after this week

This is a practical foundation, not a claim of production readiness or expert-level Kubernetes experience. Once project requirements are known, deepen Terraform/IaC, cloud IAM, network policies, multi-node Kafka replication, disaster recovery, tracing, GitOps and managed Kubernetes as relevant. Keep investing in failure recovery and documenting actual measurements.
