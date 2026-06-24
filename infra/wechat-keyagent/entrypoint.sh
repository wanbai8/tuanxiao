#!/bin/sh
set -eu

INTERVAL="${KEYAGENT_INTERVAL_SEC:-300}"
KEYS_JSON="${KEYS_DIR}/all_keys.json"
DECRYPTED="${DECRYPTED_DIR}"
TOOL_DIR="/opt/wechat-decrypt"

log() { echo "[keyagent] $*"; }

find_db_dir() {
  # shellcheck disable=SC2086
  for d in ${WECHAT_DATA_GLOB:-/data/xwechat_files/*/db_storage}; do
    if [ -d "$d" ] && ls "$d"/*.db >/dev/null 2>&1; then
      echo "$d"
      return 0
    fi
  done
  return 1
}

extract_keys() {
  db_dir="$1"
  mkdir -p "$(dirname "$KEYS_JSON")"
  log "scan keys db_dir=$db_dir process=$WECHAT_PROCESS_NAME"
  cd "$TOOL_DIR"
  if [ -f find_all_keys_linux.py ]; then
    WECHAT_PROCESS="$WECHAT_PROCESS_NAME" python3 find_all_keys_linux.py \
      --db-dir "$db_dir" \
      --output "$KEYS_JSON" 2>&1 || true
  elif [ -f find_all_keys.py ]; then
    python3 find_all_keys.py --db-dir "$db_dir" --output "$KEYS_JSON" 2>&1 || true
  else
    log "WARN: no key extractor script in wechat-decrypt"
    return 1
  fi
  [ -s "$KEYS_JSON" ]
}

decrypt_dbs() {
  db_dir="$1"
  mkdir -p "$DECRYPTED"
  cd "$TOOL_DIR"
  if [ -f decrypt_db.py ] && [ -s "$KEYS_JSON" ]; then
    log "decrypt -> $DECRYPTED"
    python3 decrypt_db.py \
      --db-dir "$db_dir" \
      --keys-file "$KEYS_JSON" \
      --output-dir "$DECRYPTED" 2>&1 || true
  fi
}

log "started interval=${INTERVAL}s"

while true; do
  if db_dir="$(find_db_dir)"; then
    if extract_keys "$db_dir"; then
      decrypt_dbs "$db_dir"
      log "ok keys+decrypt"
    else
      log "skip: keys not ready (is wechat logged in?)"
    fi
  else
    log "skip: db_storage not found yet (login wechat first)"
  fi
  sleep "$INTERVAL"
done
