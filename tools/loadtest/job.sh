#!/usr/bin/env bash
# runs the load job: builds the fixtures on the host, then load-tests the service image on an internal Docker
# network, where it can call nothing outside, and prints the summary; the numbers never fail the job.
#   bash tools/loadtest/job.sh WORKDIR                  the whole job, results in WORKDIR/results
#   bash tools/loadtest/job.sh --fixtures-only WORKDIR  the fixture build only, no Docker
# needs git, python 3.11+, drifter (pip install -e .), and for the whole job docker and locust (requirements-load.txt)
set -euo pipefail

FIXTURES_ONLY=0
if [ "${1:-}" = "--fixtures-only" ]; then FIXTURES_ONLY=1; shift; fi
WORK="$(mkdir -p "${1:?usage: job.sh [--fixtures-only] WORKDIR}" && cd "$1" && pwd)"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$HERE/../.." && pwd)"

# pins every fixture: the pod suite's two contract repositories, mirrored whole, and psf/requests v2.34.2 (E22-a)
MODEL_FIXTURES="kaan-kanadasi/doc-tracker-model-fixtures"
DRIFT_FIXTURES="ParthGupta06/doc-tracker-fixtures"
PLAIN_COMMIT="871c9b156d87040346ef667ace936bf72a6a9c1e"   # Python code, no /models yet
MODELS_COMMIT="9f79b3abadd445010e876177ed42745079397d47"  # /models as drifter init writes it
REQUESTS_COMMIT="6e83187b8feb273ed4c6cdab5efd8d54901dfab3"
COPIES=40
RATES="${LOADTEST_RATES:-1 3 5 10 100}"
DURATION="${LOADTEST_DURATION:-180}"
WARMUP="${LOADTEST_WARMUP:-90}"
LOCUST_TIME="${LOADTEST_LOCUST_TIME:-2m}"
IMAGE="drifter-loadtest:local"
NET="drifter-loadtest"

serve() {
  # lets the container's git serve partial clones and any commit, as GitHub does
  git -C "$1" config uploadpack.allowFilter true
  git -C "$1" config uploadpack.allowAnySHA1InWant true
}

build_fixtures() {
  local remotes="$WORK/remotes"
  rm -rf "$remotes" "$WORK/src"
  mkdir -p "$remotes/kaan-kanadasi" "$remotes/ParthGupta06" "$remotes/lt" "$WORK/src"
  git clone -q --mirror "https://github.com/$MODEL_FIXTURES.git" "$remotes/$MODEL_FIXTURES.git"
  git clone -q --mirror "https://github.com/$DRIFT_FIXTURES.git" "$remotes/$DRIFT_FIXTURES.git"

  # commits drifter init's /models into a requests checkout at the pinned release, so parse cost and memory show
  local src="$WORK/src/requests"
  git clone -q --no-checkout https://github.com/psf/requests.git "$src"
  git -C "$src" checkout -q -B main "$REQUESTS_COMMIT"
  git -C "$src" config user.email "loadtest@drifter.invalid"
  git -C "$src" config user.name "drifter load test"
  drifter init --repo "$src" >/dev/null
  git -C "$src" add -A
  git -C "$src" commit -q -m "Commit /models as drifter init writes it"
  git -C "$src" rev-parse HEAD > "$WORK/requests.head"

  git init -q --bare -b main "$remotes/lt/requests.git"
  git -C "$src" push -q "$remotes/lt/requests.git" main
  for i in $(seq -w 1 "$COPIES"); do
    git clone -q --bare "$remotes/lt/requests.git" "$remotes/lt/requests-$i.git"
  done
  for bare in "$remotes"/*/*.git; do serve "$bare"; done
  echo "FIXTURES ready $(ls -d "$remotes"/*/*.git | wc -l)"
}

start_container() {
  # starts a fresh container on the internal network, prints its address once health answers
  local name="$1"
  docker run -d --name "$name" --network "$NET" --tmpfs /app/runs:uid=10001,gid=10001,mode=0700 \
    --mount "type=bind,src=$WORK/remotes,dst=/remotes,readonly" \
    -e DRIFTER_REMOTE_BASE_URL=file:///remotes/ \
    "$IMAGE" >/dev/null
  local ip
  ip="$(docker inspect -f "{{(index .NetworkSettings.Networks \"$NET\").IPAddress}}" "$name")"
  for _ in $(seq 1 60); do
    if curl -sf -o /dev/null --max-time 2 "http://$ip:8000/system/health"; then echo "$ip"; return 0; fi
    sleep 1
  done
  echo "container $name did not answer health" >&2
  docker logs "$name" >&2 || true
  return 1
}

saved_run() {
  # makes one check on container $1 at $2 and prints its analysis id, for the probes of GET /system/analysis/{id};
  # a failed check here is a setup failure, so it prints the answer and the container's log and ends the job
  local body
  body="$(curl -s --max-time 90 -H "Content-Type: application/json" \
    -d "{\"repository\": \"$3\", \"commit_id\": \"$4\"}" "http://$2:8000/system/analyze")"
  if ! python -c "import json, sys; print(json.loads(sys.argv[1])['analysis_id'])" "$body" 2>/dev/null; then
    echo "the first check on $1 failed: $body" >&2
    docker logs "$1" 2>&1 | tail -40 >&2
    return 1
  fi
}

alive() {
  # ends the job when the container died during its run: a dead container is a failure, not a number
  if [ "$(docker inspect -f '{{.State.Running}}' "$1" 2>/dev/null)" != "true" ]; then
    echo "container $1 died during its run" >&2
    docker logs "$1" 2>&1 | tail -40 >&2
    exit 1
  fi
}

sample_stats() {
  # appends the container's memory use once a second until the container is gone
  while docker stats --no-stream --format '{{.MemUsage}}' "$1" >> "$2" 2>/dev/null; do sleep 1; done
}

stop_container() {
  # removes the container, running or not
  docker rm -f "$1" >/dev/null 2>&1 || true
}

cleanup() {
  # removes every load-test container and the network, on any exit
  docker ps -aq --filter "name=^lt-" | xargs -r docker rm -f >/dev/null 2>&1 || true
  docker network rm "$NET" >/dev/null 2>&1 || true
}

build_fixtures
if [ "$FIXTURES_ONLY" = 1 ]; then exit 0; fi

# hands the bare repositories to the image's uid 10001, since git refuses to serve a repository another user owns
sudo chown -R 10001:10001 "$WORK/remotes"

RESULTS="$WORK/results"
rm -rf "$RESULTS"
mkdir -p "$RESULTS/raw" "$RESULTS/locust"
trap cleanup EXIT

docker build -q -t "$IMAGE" "$REPO_ROOT" >/dev/null
cleanup
docker network create --internal "$NET" >/dev/null
if [ "$(docker network inspect -f '{{.Internal}}' "$NET")" != "true" ]; then
  echo "the network $NET is not internal; refusing to load-test" >&2
  exit 1
fi
CIDR="$(docker network inspect -f '{{(index .IPAM.Config 0).Subnet}}' "$NET")"
echo "NETWORK internal=true $CIDR"

# runs the open-loop rate grid, a fresh container per level; a GENERATOR LIMIT (exit 3) ends that fixture's ramp
for fixture in plain models; do
  commit="$PLAIN_COMMIT"; [ "$fixture" = models ] && commit="$MODELS_COMMIT"
  for rate in $RATES; do
    name="lt-grid-$fixture-$rate"
    ip="$(start_container "$name")"
    run_id="$(saved_run "$name" "$ip" "$MODEL_FIXTURES" "$commit")"
    sample_stats "$name" "$RESULTS/raw/stats-$fixture-$rate.txt" &
    status=0
    python "$HERE/loadtest.py" --host "$ip" --allowed-net "$CIDR" --repository "$MODEL_FIXTURES" \
      --commit "$commit" --fixture "$fixture" --rate "$rate" --saved-run "$run_id" \
      --duration "$DURATION" --warmup "$WARMUP" --out "$RESULTS" || status=$?
    alive "$name"
    stop_container "$name"
    wait
    if [ "$status" = 3 ]; then break; fi
    if [ "$status" != 0 ]; then echo "loadtest.py exited $status at $fixture $rate/s" >&2; exit 1; fi
  done
done

# runs the closed-loop scenarios, a fresh container each; the Sampler and Tester users come on top of the 40
head="$(cat "$WORK/requests.head")"
for scenario in S1 S2 S3 S4; do
  case "$scenario" in
    S1) users=41 rate=10 classes="S1 Sampler" ;;
    S2) users=41 rate=10 classes="S2 Sampler" ;;
    S3) users=43 rate=10 classes="S1 Tester Sampler" ;;
    S4) users=61 rate=61 classes="S4 Sampler" ;;
  esac
  name="lt-locust-$scenario"
  ip="$(start_container "$name")"
  run_id="$(saved_run "$name" "$ip" lt/requests "$head")"
  sample_stats "$name" "$RESULTS/locust/stats-$scenario.txt" &
  # accepts locust's exit 1, failed requests, as a number; 2 is a refused target and ends the job
  status=0
  # shellcheck disable=SC2086  # classes is a list of User class names
  LOADTEST_ALLOWED_NET="$CIDR" LOADTEST_HEAD="$head" LOADTEST_ANALYSIS_ID="$run_id" \
    locust -f "$HERE/locustfile.py" --headless -u "$users" -r "$rate" -t "$LOCUST_TIME" \
    --host "http://$ip:8000" --csv "$RESULTS/locust/$scenario" --only-summary $classes || status=$?
  if [ "$status" -gt 1 ]; then echo "locust exited $status in $scenario" >&2; exit 1; fi
  alive "$name"
  stop_container "$name"
  wait
  echo "SCENARIO $scenario done"
done

python "$HERE/summarize.py" "$RESULTS" | tee "$RESULTS/summary.md"
