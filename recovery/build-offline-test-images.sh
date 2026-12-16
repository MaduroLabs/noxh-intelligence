#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd -- "${script_dir}/.." && pwd)"
wheelhouse="${repo_root}/recovery/docker-artifacts/linux-x86_64"

if [[ ! -d "${wheelhouse}" ]]; then
  printf 'wheelhouse not found: %s\n' "${wheelhouse}" >&2
  exit 1
fi

wheel_count="$(find "${wheelhouse}" -maxdepth 1 -type f -name '*.whl' -print | wc -l)"
if [[ "${wheel_count}" -ne 30 ]]; then
  printf 'expected 30 wheels, found %s in %s\n' "${wheel_count}" "${wheelhouse}" >&2
  exit 1
fi

for image in python:3.12-slim-bookworm; do
  docker image inspect "${image}" >/dev/null
done

docker build \
  --network none \
  --pull=false \
  --platform linux/amd64 \
  --tag noxh-poc03-test-offline:latest \
  --file "${repo_root}/recovery/offline-docker/poc03-test.Dockerfile" \
  "${repo_root}"

docker build \
  --network none \
  --pull=false \
  --platform linux/amd64 \
  --tag noxh-poc01-test-offline:latest \
  --file "${repo_root}/recovery/offline-docker/poc01-test.Dockerfile" \
  "${repo_root}"
