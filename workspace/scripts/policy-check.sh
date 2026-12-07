#!/bin/sh
# policy-check.sh — Deterministic Policy-as-Code gate for Azure Bicep and Kubernetes YAML.
# Portable POSIX sh (macOS BSD sh + Alpine BusyBox sh).
# Exit 0: all files pass | Exit 1: policy violation | Exit 2: usage error.

if [ "$#" -eq 0 ]; then
  echo "usage: sh scripts/policy-check.sh <file> [<file> ...]" >&2
  exit 2
fi

status=0

add_violation() {
  violations="${violations}
  - $1"
}

check_naming() {
  name="$1"
  if [ -z "$name" ]; then
    add_violation "missing resource or metadata name"
    return
  fi
  case "$name" in
    *[A-Z]*)
      if printf '%s' "$name" | grep -q '[A-Z]'; then
        add_violation "name '$name' contains uppercase letters; use lowercase"
      fi
      ;;
  esac
  case "$name" in
    *_*) add_violation "name '$name' contains underscores; use hyphens (<team>-<env>-<name>)" ;;
  esac
  envpart=$(printf '%s' "$name" | cut -d- -f2)
  case "$envpart" in
    dev|test|prod) : ;;
    *) add_violation "name '$name' must have dev, test, or prod as the second hyphen segment" ;;
  esac
  case "$name" in
    *-*-*) : ;;
    *) add_violation "name '$name' must match <team>-<env>-<name>" ;;
  esac
}

check_bicep() {
  file="$1"
  for tag in owner costcenter env; do
    if ! grep -qE "^[[:space:]]*${tag}[[:space:]]*:" "$file"; then
      add_violation "missing required tag: ${tag}"
    fi
  done

  pub=$(grep -iE "publicNetworkAccess[[:space:]]*:[[:space:]]*'[^']+'" "$file" | head -n 1 | sed "s/.*'\([^']*\)'.*/\1/")
  if [ -z "$pub" ]; then
    add_violation "missing publicNetworkAccess; must be 'Disabled'"
  elif [ "$pub" != "Disabled" ]; then
    add_violation "publicNetworkAccess is '$pub'; must be 'Disabled'"
  fi

  tls=$(grep -iE "minimumTlsVersion[[:space:]]*:[[:space:]]*'[^']+'" "$file" | head -n 1 | sed "s/.*'\([^']*\)'.*/\1/")
  case "$tls" in
    TLS1_2|TLS1_3) : ;;
    "") add_violation "missing minimumTlsVersion; minimum TLS1_2 is required" ;;
    *) add_violation "minimumTlsVersion is '$tls'; minimum TLS1_2 is required" ;;
  esac

  name=$(grep -E "^[[:space:]]*name[[:space:]]*:[[:space:]]*'[^']+'" "$file" | head -n 1 | sed "s/.*'\([^']*\)'.*/\1/")
  check_naming "$name"
}

check_k8s() {
  file="$1"
  for label in owner costcenter env; do
    if ! grep -qE "^[[:space:]]*${label}[[:space:]]*:[[:space:]]*[^[:space:]]+" "$file"; then
      add_violation "missing required label: ${label}"
    fi
  done

  name=$(grep -E "^[[:space:]]*name[[:space:]]*:" "$file" | head -n 1 | sed "s/^[[:space:]]*name[[:space:]]*:[[:space:]]*//" | tr -d "'\"")
  check_naming "$name"

  if ! grep -qE "^[[:space:]]*runAsNonRoot[[:space:]]*:[[:space:]]*true([[:space:]]|$)" "$file"; then
    add_violation "missing securityContext.runAsNonRoot: true"
  fi
  if ! grep -qE "^[[:space:]]*allowPrivilegeEscalation[[:space:]]*:[[:space:]]*false([[:space:]]|$)" "$file"; then
    add_violation "missing securityContext.allowPrivilegeEscalation: false"
  fi
  if ! grep -qE "^[[:space:]]*requests[[:space:]]*:" "$file"; then
    add_violation "missing container resources.requests (cpu and memory)"
  fi
  if ! grep -qE "^[[:space:]]*limits[[:space:]]*:" "$file"; then
    add_violation "missing container resources.limits (cpu and memory)"
  fi
  if ! grep -qE "^[[:space:]]*cpu[[:space:]]*:" "$file"; then
    add_violation "missing cpu resource specification"
  fi
  if ! grep -qE "^[[:space:]]*memory[[:space:]]*:" "$file"; then
    add_violation "missing memory resource specification"
  fi

  images=$(grep -E "^[[:space:]]*(-[[:space:]]*)?image[[:space:]]*:" "$file" | sed "s/^[[:space:]]*-\{0,1\}[[:space:]]*image[[:space:]]*:[[:space:]]*//" | tr -d "'\"")
  if [ -z "$images" ]; then
    add_violation "missing container image declaration"
  else
    for img in $images; do
      tail_part=${img##*/}
      case "$tail_part" in
        *:latest) add_violation "image '$img' uses forbidden ':latest' tag" ;;
        *:*) : ;;
        *) add_violation "image '$img' must declare an explicit version tag" ;;
      esac
    done
  fi

  if grep -qE "^[[:space:]]*type[[:space:]]*:[[:space:]]*(LoadBalancer|NodePort)([[:space:]]|$)" "$file"; then
    add_violation "service type LoadBalancer/NodePort is forbidden; use ClusterIP"
  fi
}

for file in "$@"; do
  if [ ! -f "$file" ]; then
    echo "FAIL $file — file not found"
    status=1
    continue
  fi

  violations=""
  case "$file" in
    *.bicep) check_bicep "$file" ;;
    *.yaml|*.yml) check_k8s "$file" ;;
    *)
      echo "FAIL $file — unsupported extension (expected .bicep, .yaml, or .yml)"
      status=1
      continue
      ;;
  esac

  if [ -n "$violations" ]; then
    echo "FAIL $file — non-compliant with platform standards:"
    printf '%s\n' "$violations"
    status=1
  else
    echo "PASS $file — compliant with platform standards"
  fi
done

if [ "$status" -ne 0 ]; then
  echo
  echo "policy-check: at least one file failed compliance checks."
fi

exit "$status"
