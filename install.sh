#!/usr/bin/env bash
set -euo pipefail

TARGET_DIR="${1:-${HOME}/.cursor/skills}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_ROOT="${REPO_ROOT}/skills"

mkdir -p "${TARGET_DIR}"

for skill_dir in "${SKILLS_ROOT}"/*/; do
    skill_name="$(basename "${skill_dir}")"
    link_path="${TARGET_DIR}/${skill_name}"
    rm -rf "${link_path}"
    ln -s "${skill_dir%/}" "${link_path}"
    echo "Linked ${skill_name} -> ${link_path}"
done
