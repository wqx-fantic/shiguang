# SSL 证书目录

将证书放入本目录（勿提交 Git）：

| 文件 | 说明 |
|------|------|
| `fullchain.pem` | 证书链（如 `*_bundle.crt` / `*_bundle.pem`） |
| `privkey.pem` | 私钥（如 `*.key`） |

容器内挂载为 `/etc/nginx/ssl/`。配置见 [`../conf.d/default.conf`](../conf.d/default.conf)。

更新证书后：

```bash
docker compose -f deploy/docker-compose.prod.yml --env-file deploy/.env exec nginx nginx -t
docker compose -f deploy/docker-compose.prod.yml --env-file deploy/.env up -d nginx
```
