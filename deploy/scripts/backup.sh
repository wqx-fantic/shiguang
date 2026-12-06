#!/usr/bin/env bash
# 全量备份：Postgres 逻辑备份 + MinIO 对象 + 部署配置
#
# 用法（在项目根目录）：
#   ./deploy/scripts/backup.sh [输出目录]
#
# 产物：<输出目录>/shiguang-backup-<时间戳>/
#   ├── shiguang.dump          业务库（custom 格式，pg_restore 用）
#   ├── shiguang_collect.dump  采集库
#   ├── minio/                 对象存储镜像
#   ├── env.snapshot           deploy/.env 副本（含密钥，注意保管）
#   └── MANIFEST.txt           版本与校验信息
#
# 为什么用 pg_dump 而不是打包数据目录：
#   数据目录二进制格式绑定 PG 大版本 + libc collation，换镜像或换机器直接复制会起不来。

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ENV_FILE="${ROOT_DIR}/deploy/.env"
OUT_ROOT="${1:-${ROOT_DIR}/backups}"
STAMP="$(date +%Y%m%d-%H%M%S)"
OUT_DIR="${OUT_ROOT}/shiguang-backup-${STAMP}"

PG_CONTAINER="shiguang-postgres"
MINIO_CONTAINER="shiguang-minio"

log() { printf '\033[0;36m[backup]\033[0m %s\n' "$*"; }
die() { printf '\033[0;31m[backup] %s\033[0m\n' "$*" >&2; exit 1; }

[[ -f "${ENV_FILE}" ]] || die "缺少 ${ENV_FILE}"
# shellcheck disable=SC1090
set -a; source "${ENV_FILE}"; set +a

PG_USER="${POSTGRES_USER:-shiguang}"
PG_DB="${POSTGRES_DB:-shiguang}"
COLLECT_DB="shiguang_collect"
BUCKET="${STORAGE_BUCKET:-shiguang}"

docker inspect "${PG_CONTAINER}" >/dev/null 2>&1 || die "容器 ${PG_CONTAINER} 未运行"

mkdir -p "${OUT_DIR}"
log "输出目录 ${OUT_DIR}"

# --- Postgres ---------------------------------------------------------------
# -Fc（custom 格式）才能在 restore 时按对象挑选、并行恢复；纯 SQL 文本做不到。
log "导出 ${PG_DB} ..."
docker exec "${PG_CONTAINER}" pg_dump -U "${PG_USER}" -d "${PG_DB}" -Fc \
  > "${OUT_DIR}/${PG_DB}.dump"

if docker exec "${PG_CONTAINER}" psql -U "${PG_USER}" -lqt \
    | cut -d'|' -f1 | grep -qw "${COLLECT_DB}"; then
  log "导出 ${COLLECT_DB} ..."
  docker exec "${PG_CONTAINER}" pg_dump -U "${PG_USER}" -d "${COLLECT_DB}" -Fc \
    > "${OUT_DIR}/${COLLECT_DB}.dump"
else
  log "跳过 ${COLLECT_DB}（不存在）"
fi

# --- MinIO ------------------------------------------------------------------
if docker inspect "${MINIO_CONTAINER}" >/dev/null 2>&1; then
  log "镜像 MinIO bucket ${BUCKET} ..."
  mkdir -p "${OUT_DIR}/minio"
  docker run --rm \
    --network shiguang_shiguang \
    -v "${OUT_DIR}/minio:/backup" \
    --entrypoint /bin/sh \
    minio/mc:latest -c "
      mc alias set src http://minio:9000 '${STORAGE_ACCESS_KEY}' '${STORAGE_SECRET_KEY}' >/dev/null &&
      mc mirror --overwrite --remove src/${BUCKET} /backup/${BUCKET}
    "
else
  log "跳过 MinIO（容器未运行）"
fi

# --- 配置与清单 --------------------------------------------------------------
cp "${ENV_FILE}" "${OUT_DIR}/env.snapshot"
chmod 600 "${OUT_DIR}/env.snapshot"

{
  echo "created_at=$(date -Iseconds)"
  echo "pg_image=$(docker inspect -f '{{.Config.Image}}' "${PG_CONTAINER}")"
  echo "pg_version=$(docker exec "${PG_CONTAINER}" psql -U "${PG_USER}" -d "${PG_DB}" -tAc 'SHOW server_version')"
  echo "alembic_head=$(docker exec "${PG_CONTAINER}" psql -U "${PG_USER}" -d "${PG_DB}" -tAc \
    "SELECT version_num FROM alembic_version" 2>/dev/null || echo unknown)"
  echo "extensions=$(docker exec "${PG_CONTAINER}" psql -U "${PG_USER}" -d "${PG_DB}" -tAc \
    "SELECT string_agg(extname, ',' ORDER BY extname) FROM pg_extension")"
  echo "git_commit=$(git -C "${ROOT_DIR}" rev-parse --short HEAD 2>/dev/null || echo unknown)"
} > "${OUT_DIR}/MANIFEST.txt"

log "完成：$(du -sh "${OUT_DIR}" | cut -f1)"
cat "${OUT_DIR}/MANIFEST.txt"
