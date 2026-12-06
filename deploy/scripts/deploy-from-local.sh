#!/usr/bin/env bash
# 从本机打包、构建镜像、上传并更新生产环境
# 前置: source deploy/.env.local
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
DEPLOY_DIR="${ROOT}/deploy"
TARBALL="${TARBALL:-/tmp/shiguang-deploy.tar.gz}"
IMAGES_TAR="${IMAGES_TAR:-/tmp/shiguang-images.tar.gz}"

: "${DEPLOY_SSH_HOST:?请先 source deploy/.env.local}"
: "${DEPLOY_SSH_USER:?请先 source deploy/.env.local}"
: "${DEPLOY_SSH_PORT:=22}"
: "${DEPLOY_APP_ROOT:=/opt/shiguang}"
: "${DEPLOY_ENV_FILE:=deploy/.env}"

SSH_OPTS=(-o StrictHostKeyChecking=no -p "${DEPLOY_SSH_PORT}")
SCP_OPTS=(-o StrictHostKeyChecking=no -P "${DEPLOY_SSH_PORT}")

ssh_cmd() {
  if [[ -n "${DEPLOY_SSH_PASSWORD:-}" ]] && command -v sshpass >/dev/null; then
    sshpass -e ssh "${SSH_OPTS[@]}" "${DEPLOY_SSH_USER}@${DEPLOY_SSH_HOST}" "$@"
  elif [[ -n "${DEPLOY_SSH_KEY_PATH:-}" ]]; then
    ssh -i "${DEPLOY_SSH_KEY_PATH}" "${SSH_OPTS[@]}" "${DEPLOY_SSH_USER}@${DEPLOY_SSH_HOST}" "$@"
  else
    ssh "${SSH_OPTS[@]}" "${DEPLOY_SSH_USER}@${DEPLOY_SSH_HOST}" "$@"
  fi
}

scp_cmd() {
  if [[ -n "${DEPLOY_SSH_PASSWORD:-}" ]] && command -v sshpass >/dev/null; then
    sshpass -e scp "${SCP_OPTS[@]}" "$@"
  elif [[ -n "${DEPLOY_SSH_KEY_PATH:-}" ]]; then
    scp -i "${DEPLOY_SSH_KEY_PATH}" "${SCP_OPTS[@]}" "$@"
  else
    scp "${SCP_OPTS[@]}" "$@"
  fi
}

echo "==> 构建前端 dist"
cd "${ROOT}/frontend"
VITE_API_BASE_URL=/api/v1 npx pnpm build

echo "==> 打包代码"
"${DEPLOY_DIR}/scripts/package.sh" "${TARBALL}"

echo "==> 构建 linux/amd64 镜像"
docker build --platform linux/amd64 -t shiguang-api:latest "${ROOT}/backend"
docker build --platform linux/amd64 -t shiguang-collector:latest "${ROOT}/collector"
docker build --platform linux/amd64 -t shiguang-frontend:latest "${ROOT}/frontend"

echo "==> 导出镜像"
docker save shiguang-api:latest shiguang-collector:latest shiguang-frontend:latest | gzip > "${IMAGES_TAR}"

ENV_SRC="${DEPLOY_ENV_FILE}"
[[ "${ENV_SRC}" != /* ]] && ENV_SRC="${ROOT}/${ENV_SRC}"
[[ -f "${ENV_SRC}" ]] || ENV_SRC="${DEPLOY_DIR}/.env"
[[ -f "${ENV_SRC}" ]] || { echo "缺少生产 env，请配置 deploy/.env"; exit 1; }

echo "==> 上传到 ${DEPLOY_SSH_HOST}"
scp_cmd "${TARBALL}" "${DEPLOY_SSH_USER}@${DEPLOY_SSH_HOST}:/tmp/shiguang-deploy.tar.gz"
scp_cmd "${ENV_SRC}" "${DEPLOY_SSH_USER}@${DEPLOY_SSH_HOST}:/tmp/shiguang.env"
scp_cmd "${IMAGES_TAR}" "${DEPLOY_SSH_USER}@${DEPLOY_SSH_HOST}:/tmp/shiguang-images.tar.gz"

echo "==> 服务器解压并重启"
ssh_cmd bash -s <<REMOTE
set -euo pipefail
mkdir -p ${DEPLOY_APP_ROOT}
tar -xzf /tmp/shiguang-deploy.tar.gz -C ${DEPLOY_APP_ROOT}
mv /tmp/shiguang.env ${DEPLOY_APP_ROOT}/deploy/.env
# pgvector 镜像是 Debian 基底，postgres 用户是 uid 999（alpine 镜像时期是 70）
chown 999:999 ${DEPLOY_APP_ROOT}/data/postgres 2>/dev/null || true
gunzip -c /tmp/shiguang-images.tar.gz | docker load
cd ${DEPLOY_APP_ROOT}/deploy
docker compose -f docker-compose.prod.yml --env-file .env up -d --no-build
sleep 15
docker compose -f docker-compose.prod.yml ps
curl -sf http://127.0.0.1/api/v1/health && echo " API OK"
curl -sf http://127.0.0.1/api/v1/ready && echo " Ready OK"
REMOTE

echo "==> 完成: http://${DEPLOY_SSH_HOST}/"
