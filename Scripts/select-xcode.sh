#!/usr/bin/env bash
# Select Xcode 27.3 (build 27C47) for Quartz CI.
set -euo pipefail

REQUIRED_VERSION="27.3"
REQUIRED_BUILD="27C47"
CANDIDATES=(
    "/Applications/Xcode_${REQUIRED_VERSION}.app"
    "/Applications/Xcode_${REQUIRED_VERSION}.0.app"
    "/Applications/Xcode_${REQUIRED_VERSION}_Release_Candidate.app"
)

selected=""
for app in "${CANDIDATES[@]}"; do
    if [[ -d "${app}/Contents/Developer" ]]; then
        selected="$app"
        break
    fi
done

if [[ -z "$selected" ]]; then
    current_developer_dir="$(xcode-select -p 2>/dev/null || true)"
    if [[ -n "$current_developer_dir" && -d "$current_developer_dir" ]]; then
        current_app="$(cd "${current_developer_dir}/../.." && pwd)"
        if DEVELOPER_DIR="${current_app}/Contents/Developer" xcodebuild -version | grep -qx "Xcode ${REQUIRED_VERSION}"; then
            selected="$current_app"
        fi
    fi
fi

if [[ -z "$selected" ]]; then
    echo "error: Xcode ${REQUIRED_VERSION} (${REQUIRED_BUILD}) is required" >&2
    ls -1 /Applications/Xcode*.app 2>/dev/null >&2 || true
    xcodebuild -version >&2 || true
    exit 1
fi

developer_dir="${selected}/Contents/Developer"
if [[ -n "${GITHUB_ACTIONS:-}" ]]; then
    sudo xcode-select -s "$developer_dir"
fi
export DEVELOPER_DIR="$developer_dir"

version_output="$(xcodebuild -version)"
printf '%s\n' "$version_output"
if ! grep -qx "Xcode ${REQUIRED_VERSION}" <<< "$version_output"; then
    echo "error: selected ${selected} is not Xcode ${REQUIRED_VERSION}" >&2
    exit 1
fi
if ! grep -qx "Build version ${REQUIRED_BUILD}" <<< "$version_output"; then
    echo "error: selected ${selected} is not Xcode ${REQUIRED_VERSION} build ${REQUIRED_BUILD}" >&2
    exit 1
fi

if [[ -n "${GITHUB_ENV:-}" ]]; then
    printf 'DEVELOPER_DIR=%s\n' "$developer_dir" >> "$GITHUB_ENV"
fi
