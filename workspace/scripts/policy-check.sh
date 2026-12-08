#!/bin/sh
# policy-check.sh — Deterministic Policy-as-Code gate for On-Premise Option A:
#   1) Hardened Ansible playbooks (*.ansible.yml) + native ansible-playbook --syntax-check
#   2) Kubernetes tenant isolation manifests (*tenant*.yaml or kind: Namespace)
#   3) Kubernetes application workloads (*.yaml / *.yml)
#
# Portable POSIX sh (macOS BSD sh + Alpine BusyBox sh).
# Exit 0: all files pass | Exit 1: policy violation | Exit 2: usage error.

if [ "$#" -eq 0 ]; then
  echo "usage: sh scripts/policy-check.sh <file> [<file> ...]" >&2
  exit 2
fi

SCRIPT_DIR=$(CDPATH='' cd "$(dirname "$0")" && pwd)
WS_DIR=$(CDPATH='' cd "$SCRIPT_DIR/.." && pwd)
INFRA_DIR="$WS_DIR/infra"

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
  if printf '%s' "$name" | grep -q '[A-Z]'; then
    add_violation "name '$name' contains uppercase letters; use lowercase"
  fi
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

check_ansible() {
  file="$1"
  for key in owner costcenter env; do
    if ! grep -qE "^[[:space:]]*${key}[[:space:]]*:[[:space:]]*[^[:space:]]+" "$file"; then
      add_violation "missing required governance metadata: ${key}"
    fi
  done

  res_name=$(grep -E "^[[:space:]]*resource_name[[:space:]]*:" "$file" | head -n 1 | sed "s/^[[:space:]]*resource_name[[:space:]]*:[[:space:]]*//" | tr -d "'\"")
  check_naming "$res_name"

  hosts_val=$(grep -E "^[[:space:]]*(-[[:space:]]*)?hosts[[:space:]]*:" "$file" | head -n 1 | sed "s/^[[:space:]]*-\{0,1\}[[:space:]]*hosts[[:space:]]*:[[:space:]]*//" | tr -d "'\"")
  if [ -z "$hosts_val" ]; then
    add_violation "missing hosts declaration in playbook"
  elif [ "$hosts_val" = "*" ] || [ "$hosts_val" = "all" ]; then
    add_violation "hosts '$hosts_val' is overly broad; target an explicit inventory group"
  fi

  if ! grep -qiE "^[[:space:]]*become[[:space:]]*:[[:space:]]*false([[:space:]]|$)" "$file"; then
    add_violation "play-level become: false is required (escalate per-task only)"
  fi

  if grep -qE "chmod[[:space:]]+666([[:space:]]|$)" "$file"; then
    add_violation "forbidden chmod 666 permission weakening detected"
  fi

  if grep -qiE "(validate_certs[[:space:]]*:[[:space:]]*false|verify_ssl[[:space:]]*:[[:space:]]*false|insecure[[:space:]]*:[[:space:]]*true)" "$file"; then
    add_violation "insecure TLS bypass flag detected (validate_certs/verify_ssl/insecure)"
  fi

  if grep -qE "ansible_(os_family|distribution|default_ipv4|user_id)" "$file"; then
    add_violation "deprecated top-level ansible_* fact detected; use ansible_facts['...']"
  fi

  # Check shell/command tasks include changed_when/creates/removes within the task stanza
  shell_bad=$(awk '
    /^[[:space:]]*(ansible\.builtin\.)?(shell|command)[[:space:]]*:/ {
      found = 0
      for (i = 0; i < 6; i++) {
        if (i > 0 && getline <= 0) break
        if ($0 ~ /(changed_when|creates|removes)[[:space:]]*:/) { found = 1; break }
      }
      if (!found) { print "1"; exit }
    }
  ' "$file")
  if [ "$shell_bad" = "1" ]; then
    add_violation "shell/command task must declare explicit changed_when, creates, or removes"
  fi

  if command -v ansible-playbook >/dev/null 2>&1; then
    if [ -f "$INFRA_DIR/ansible.cfg" ] && [ -f "$INFRA_DIR/inventory/hosts.yml" ]; then
      if ! ANSIBLE_CONFIG="$INFRA_DIR/ansible.cfg" \
           ANSIBLE_HOME=/tmp/ansible-home \
           ANSIBLE_LOCAL_TEMP=/tmp/ansible-local \
           ansible-playbook -i "$INFRA_DIR/inventory/hosts.yml" --syntax-check "$file" >/dev/null 2>&1; then
        add_violation "native ansible-playbook --syntax-check failed"
      fi
    fi
  fi
}

check_k8s_tenant() {
  file="$1"
  for label in owner costcenter env; do
    if ! grep -qE "^[[:space:]]*${label}[[:space:]]*:[[:space:]]*[^[:space:]]+" "$file"; then
      add_violation "missing required label: ${label}"
    fi
  done

  name=$(grep -E "^[[:space:]]*name[[:space:]]*:" "$file" | head -n 1 | sed "s/^[[:space:]]*name[[:space:]]*:[[:space:]]*//" | tr -d "'\"")
  check_naming "$name"

  for kind_req in Namespace ResourceQuota NetworkPolicy; do
    if ! grep -qE "^[[:space:]]*kind[[:space:]]*:[[:space:]]*${kind_req}([[:space:]]|$)" "$file"; then
      add_violation "tenant isolation manifest must include kind: ${kind_req}"
    fi
  done

  if ! grep -q "Ingress" "$file" || ! grep -q "Egress" "$file"; then
    add_violation "NetworkPolicy must enforce default-deny for both Ingress and Egress"
  fi
}

check_k8s_app() {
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
    *.ansible.yml|*.ansible.yaml)
      check_ansible "$file"
      ;;
    *tenant*.yaml|*tenant*.yml)
      check_k8s_tenant "$file"
      ;;
    *.yaml|*.yml)
      if grep -qE "^[[:space:]]*kind[[:space:]]*:[[:space:]]*Namespace([[:space:]]|$)" "$file"; then
        check_k8s_tenant "$file"
      else
        check_k8s_app "$file"
      fi
      ;;
    *)
      echo "FAIL $file — unsupported extension (expected .ansible.yml, .yaml, or .yml)"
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
