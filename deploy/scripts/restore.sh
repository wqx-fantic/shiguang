#!/usr/bin/env bash
# 从 backup.sh 的产物恢复到当前运行的栈。
#
# 用法（在项目根目录）：
#   ./deploy/scripts/restore.sh backups/shiguang-backup-20260821-090000
#
# 前置：docker compose 已经把 postgres / minio 拉起来（可以是空库）。
# 会覆盖同名数据库，执行前脚本会要求输入 yes 确认。

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ENV_FILE="${ROOT_DIR}/deploy/.env"
SRC_DIR="${1:-}"

PG_CONTAINER="shiguang-postgres"
MINIO_CONTAINER="shiguang-minio"

log() { printf '\033[0;36m[restore]\033[0m %s\n' "$*"; }
die() { printf '\033[0;31m[restore] %s\033[0m\n' "$*" >&2; exit 1; }

[[ -n "${SRC_DIR}" ]] || die "用法：$0 <备份目录>"
[[ -d "${SRC_DIR}" ]] || die "备份目录不存在：${SRC_DIR}"
[[ -f "${ENV_FILE}" ]] || die "缺少 ${ENV_FILE}"

# shellcheck disable=SC1090
set -a; source "${ENV_FILE}"; set +a

PG_USER="${POSTGRES_USER:-shiguang}"
PG_DB="${POSTGRES_DB:-shiguang}"
COLLECT_DB="shiguang_collect"
BUCKET="${STORAGE_BUCKET:-shiguang}"

[[ -f "${SRC_DIR}/MANIFEST.txt" ]] && cat "${SRC_DIR}/MANIFEST.txt"
printf '\n将覆盖数据库 %s / %s 与 bucket %s，输入 yes 继续：' "${PG_DB}" "${COLLECT_DB}" "${BUCKET}"
read -r confirm
[[ "${confirm}" == "yes" ]] || die "已取消"

docker inspect "${PG_CONTAINER}" >/dev/null 2>&1 || die "容器 ${PG_CONTAINER} 未运行"

restore_db() {
  local db="$1" dump="$2"
  [[ -f "${dump}" ]] || { log "跳过 ${db}（无 dump 文件）"; return; }
  log "重建 ${db} ..."
  # 先断开残留连接，否则 DROP DATABASE 会被占用连接卡住
  docker exec "${PG_CONTAINER}" psql -U "${PG_USER}" -d postgres -v ON_ERROR_STOP=1 -c \
    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '${db}' AND pid <> pg_backend_pid()" >/dev/null
  docker exec "${PG_CONTAINER}" psql -U "${PG_USER}" -d postgres -v ON_ERROR_STOP=1 -c \
    "DROP DATABASE IF EXISTS ${db}" >/dev/null
  docker exec "${PG_CONTAINER}" psql -U "${PG_USER}" -d postgres -v ON_ERROR_STOP=1 -c \
    "CREATE DATABASE ${db} OWNER ${PG_USER}" >/dev/null
  log "恢复 ${db} ..."
  # --no-owner：目标库属主名可能与源机不同，交给 -U 指定的角色统一接管
  docker exec -i "${PG_CONTAINER}" pg_restore -U "${PG_USER}" -d "${db}" \
    --no-owner --no-privileges < "${dump}"
}

restore_db "${PG_DB}" "${SRC_DIR}/${PG_DB}.dump"
restore_db "${COLLECT_DB}" "${SRC_DIR}/${COLLECT_DB}.dump"

if [[ -d "${SRC_DIR}/minio/${BUCKET}" ]] && docker inspect "${MINIO_CONTAINER}" >/dev/null 2>&1; then
  log "回灌 MinIO bucket ${BUCKET} ..."
  docker run --rm \
    --network shiguang_shiguang \
    -v "$(cd "${SRC_DIR}/minio" && pwd):/backup:ro" \
    --entrypoint /bin/sh \
    minio/mc:latest -c "
      mc alias set dst http://minio:9000 '${STORAGE_ACCESS_KEY}' '${STORAGE_SECRET_KEY}' >/dev/null &&
      mc mb --ignore-existing dst/${BUCKET} &&
      mc mirror --overwrite /backup/${BUCKET} dst/${BUCKET} &&
      mc anonymous set download dst/${BUCKET}
    "
else
  log "跳过 MinIO 回灌"
fi

log "恢复完成。重启 API 让连接池重连：docker restart shiguang-api"
