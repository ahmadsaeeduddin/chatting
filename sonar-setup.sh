#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
PROJECT_DIR=$PWD
CONTAINER=chat-api-sonarqube
URL=http://127.0.0.1:9000

if ! docker info >/dev/null; then
    echo "Start Docker and make sure your user can access the Docker daemon." >&2
    exit 1
fi

if docker container inspect "$CONTAINER" >/dev/null 2>&1; then
    docker start "$CONTAINER" >/dev/null
else
    docker run -d --name "$CONTAINER" \
        -p 127.0.0.1:9000:9000 \
        -e SONAR_ES_BOOTSTRAP_CHECKS_DISABLE=true \
        -v "${CONTAINER}-data:/opt/sonarqube/data" \
        sonarqube:community >/dev/null
fi

echo "Waiting for SonarQube..."
deadline=$((SECONDS + 300))
until curl -fsS --max-time 5 "$URL/api/system/status" 2>/dev/null |
    grep -Eq '"status"[[:space:]]*:[[:space:]]*"UP"'; do
    if (( SECONDS >= deadline )); then
        echo "SonarQube did not become ready. Check: docker logs $CONTAINER" >&2
        exit 1
    fi
    sleep 5
done

if [[ ! -f sonar-project.properties ]]; then
    cat > sonar-project.properties <<'PROPERTIES'
sonar.projectKey=chat-api
sonar.projectName=Chat API
sonar.sources=src
sonar.sourceEncoding=UTF-8
sonar.python.version=3.12
PROPERTIES
fi

if [[ -z "${SONAR_TOKEN:-}" ]]; then
    echo "Open $URL and sign in (first login: admin/admin)."
    echo "Create a local project matching sonar.projectKey in sonar-project.properties."
    echo "Generate a project analysis token."
    if ! IFS= read -rsp 'Paste SonarQube token: ' SONAR_TOKEN; then
        printf '\nSet SONAR_TOKEN and run the script again.\n' >&2
        exit 1
    fi
    echo
fi
: "${SONAR_TOKEN:?A token is required}"
export SONAR_TOKEN

docker run --rm \
    --network "container:$CONTAINER" \
    -e SONAR_HOST_URL="$URL" \
    -e SONAR_TOKEN \
    -v "$PROJECT_DIR:/usr/src:ro" \
    sonarsource/sonar-scanner-cli \
    -Dsonar.working.directory=/tmp/sonar-scan

echo "Scan submitted. View results at $URL"
