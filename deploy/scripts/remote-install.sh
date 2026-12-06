#!/usr/bin/env bash
# 在服务器 /opt/shiguang 目录下执行（需 root）
set -euo pipefail

APP_ROOT="/opt/shiguang"
DEPLOY_DIR="${APP_ROOT}/deploy"

echo "==> 创建目录"
mkdir -p "${APP_ROOT}/data/postgres" "${APP_ROOT}/data/redis" "${APP_ROOT}/data/minio"
mkdir -p "${APP_ROOT}/logs/nginx" "${APP_ROOT}/logs/api" "${APP_ROOT}/logs/collector"
chmod -R 755 "${APP_ROOT}/data" "${APP_ROOT}/logs"

echo "==> 检查 Docker"
if ! command -v docker >/dev/null 2>&1; then
  echo "安装 Docker..."
  curl -fsSL https://get.docker.com | sh
  systemctl enable docker
  systemctl start docker
fi

docker --version
docker compose version || {
  echo "安装 Docker Compose 插件..."
  yum install -y docker-compose-plugin 2>/dev/null || true
}

echo "==> 检查环境变量文件"
if [[ ! -f "${DEPLOY_DIR}/.env" ]]; then
  echo "错误: 缺少 ${DEPLOY_DIR}/.env，请先上传 deploy/.env"
  exit 1
fi

echo "==> 配置日志轮转"
cp "${DEPLOY_DIR}/logrotate/shiguang" /etc/logrotate.d/shiguang

echo "==> 构建并启动服务"
cd "${DEPLOY_DIR}"
docker compose -f docker-compose.prod.yml --env-file .env up -d --build

echo "==> 等待服务就绪..."
sleep 15
docker compose -f docker-compose.prod.yml ps

echo "==> 健康检查"
curl -sf http://127.0.0.1/api/v1/health && echo " API OK"
curl -sf http://127.0.0.1/ >/dev/null && echo " Frontend OK"
curl -sf http://127.0.0.1/api/v1/ready && echo " Ready OK"

echo ""
echo "部署完成。访问: $(grep ^PUBLIC_BASE_URL= .env | cut -d= -f2)"
