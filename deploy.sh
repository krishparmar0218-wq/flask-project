#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")"

# Receive the new image tag
NEW_TAG="${1:-}"

if [[ -z "$NEW_TAG" ]]; then
    echo "Usage: ./deploy.sh <image-tag>"
    exit 1
fi

if [[ ! "$NEW_TAG" =~ ^[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}$ ]]; then
    echo "Invalid image tag"
    exit 1
fi

# Capture the currently running image
CURRENT_IMAGE=$(docker inspect flask-compose-app \
    --format '{{.Config.Image}}')

OLD_TAG="${CURRENT_IMAGE##*:}"

echo "Current version: $OLD_TAG"
echo "New version: $NEW_TAG"

# Save rollback reference
echo "$OLD_TAG" > .previous-image-tag

# Pull the new image
echo "Pulling new image..."

if [[ "${LOCAL_TEST:-0}" == "1" ]]; then
    echo "Local testing mode: skipping registry pull"

    docker image inspect \
        "kiziieeeee2/flask-project:$NEW_TAG" > /dev/null
else
    IMAGE_TAG="$NEW_TAG" docker compose pull web
fi

# Verify application functionality
verify_app() {
    local max_attempts=10
    local delay=3
    local attempt

    for ((attempt=1; attempt<=max_attempts; attempt++)); do

        echo "Verification attempt $attempt/$max_attempts"

        if curl -fsS --max-time 5 http://localhost/ > /dev/null &&
           curl -fsS --max-time 5 http://localhost/health |
               python3 -c 'import sys,json; sys.exit(json.load(sys.stdin).get("status") != "healthy")' &&
           curl -fsS --max-time 5 http://localhost/db-test |
               python3 -c 'import sys,json; sys.exit(json.load(sys.stdin).get("database") != "Connected successfully")'
        then
            echo "All verification checks passed!"
            return 0
        fi

        if (( attempt < max_attempts )); then
            echo "Application not ready. Retrying in $delay seconds..."
            sleep "$delay"
        fi

    done

    echo "Verification failed after $max_attempts attempts."
    return 1
}

# Persist deployment state
save_tag() {
    if grep -q '^IMAGE_TAG=' .env; then
        sed -i "s/^IMAGE_TAG=.*/IMAGE_TAG=$1/" .env
    else
        printf '\nIMAGE_TAG=%s\n' "$1" >> .env
    fi
}

# Deploy the requested version
echo "Deploying new version..."

if IMAGE_TAG="$NEW_TAG" docker compose up \
    -d --no-deps --wait --wait-timeout 90 web &&
    docker compose restart nginx &&
    verify_app &&
    save_tag "$NEW_TAG"
then
    echo "Deployment successful!"
    exit 0
fi

# Rollback on failure
echo "Deployment failed!"
echo "Rolling back to $OLD_TAG..."

if IMAGE_TAG="$OLD_TAG" docker compose up \
    -d --no-deps --wait --wait-timeout 90 web &&
    docker compose restart nginx &&
    verify_app &&
    save_tag "$OLD_TAG"
then
    echo "Rollback successful!"
else
    echo "CRITICAL: Rollback failed!"
    echo "Manual intervention required."
fi

exit 1
