# 生产镜像：使用本地预构建的 dist/（避免在 CentOS 7 服务器上 pnpm 构建失败）
FROM nginx:1.27-alpine AS runtime

COPY dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD wget -qO- http://127.0.0.1/ >/dev/null || exit 1
