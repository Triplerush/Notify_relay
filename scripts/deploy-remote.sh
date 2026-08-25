#!/usr/bin/env bash
set -Eeuo pipefail

readonly DEPLOY_DIR="${1:?Usage: deploy-remote.sh DEPLOY_DIR}"
readonly PROJECT_NAME="notify"
readonly SERVICE_NAME="notify"
readonly NEXT_ENV="${DEPLOY_DIR}/.env.next"
readonly NEXT_COMPOSE="${DEPLOY_DIR}/compose.yaml.next"
readonly CURRENT_ENV="${DEPLOY_DIR}/.env"
readonly CURRENT_COMPOSE="${DEPLOY_DIR}/compose.yaml"
readonly PREVIOUS_ENV="${DEPLOY_DIR}/.env.previous"
readonly PREVIOUS_COMPOSE="${DEPLOY_DIR}/compose.yaml.previous"
readonly LOCK_FILE="${DEPLOY_DIR}/.deploy.lock"

compose() {
    docker compose \
        --project-name "${PROJECT_NAME}" \
        --env-file "${CURRENT_ENV}" \
        --file "${CURRENT_COMPOSE}" \
        "$@"
}

wait_until_healthy() {
    local attempt container_id status
    container_id="$(compose ps --quiet "${SERVICE_NAME}")"
    if [[ -z "${container_id}" ]]; then
        return 1
    fi

    for ((attempt = 1; attempt <= 30; attempt++)); do
        status="$(
            docker inspect \
                --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' \
                "${container_id}"
        )"
        case "${status}" in
            healthy | running)
                return 0
                ;;
            unhealthy | exited | dead)
                return 1
                ;;
        esac
        sleep 2
    done
    return 1
}

restore_previous_release() {
    if [[ ! -f "${PREVIOUS_ENV}" || ! -f "${PREVIOUS_COMPOSE}" ]]; then
        echo "Deployment failed and no previous release is available for rollback." >&2
        return 1
    fi

    echo "Restoring the previous Notify release."
    mv -- "${PREVIOUS_ENV}" "${CURRENT_ENV}"
    mv -- "${PREVIOUS_COMPOSE}" "${CURRENT_COMPOSE}"
    chmod 600 "${CURRENT_ENV}"
    chmod 644 "${CURRENT_COMPOSE}"
    compose up --detach --remove-orphans
    wait_until_healthy
}

exec 9>"${LOCK_FILE}"
if ! flock --nonblock 9; then
    echo "Another Notify deployment is already running." >&2
    exit 1
fi

if [[ ! -f "${NEXT_ENV}" || ! -f "${NEXT_COMPOSE}" ]]; then
    echo "Incoming deployment files are incomplete." >&2
    exit 1
fi

chmod 600 "${NEXT_ENV}"
chmod 644 "${NEXT_COMPOSE}"

NOTIFY_ENV_FILE=".env.next" docker compose \
    --project-name "${PROJECT_NAME}" \
    --env-file "${NEXT_ENV}" \
    --file "${NEXT_COMPOSE}" \
    config --quiet

NOTIFY_ENV_FILE=".env.next" docker compose \
    --project-name "${PROJECT_NAME}" \
    --env-file "${NEXT_ENV}" \
    --file "${NEXT_COMPOSE}" \
    pull "${SERVICE_NAME}"

has_current_env=0
has_current_compose=0
if [[ -f "${CURRENT_ENV}" ]]; then
    has_current_env=1
fi
if [[ -f "${CURRENT_COMPOSE}" ]]; then
    has_current_compose=1
fi

if ((has_current_env != has_current_compose)); then
    echo "Current deployment files are inconsistent; refusing to continue." >&2
    exit 1
fi

rm -f -- "${PREVIOUS_ENV}" "${PREVIOUS_COMPOSE}"
if ((has_current_env == 1)); then
    cp --preserve=mode -- "${CURRENT_ENV}" "${PREVIOUS_ENV}"
    cp --preserve=mode -- "${CURRENT_COMPOSE}" "${PREVIOUS_COMPOSE}"
fi

mv -- "${NEXT_ENV}" "${CURRENT_ENV}"
mv -- "${NEXT_COMPOSE}" "${CURRENT_COMPOSE}"
chmod 600 "${CURRENT_ENV}"
chmod 644 "${CURRENT_COMPOSE}"

if ! compose up --detach --remove-orphans; then
    restore_previous_release
    exit 1
fi

if ! wait_until_healthy; then
    echo "The new Notify container did not become healthy." >&2
    compose logs --no-color --tail 100 "${SERVICE_NAME}" >&2
    restore_previous_release
    exit 1
fi

rm -f -- "${PREVIOUS_ENV}" "${PREVIOUS_COMPOSE}"
echo "Notify deployment completed successfully."
