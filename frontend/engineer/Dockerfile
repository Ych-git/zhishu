# 阶段1: 构建
FROM node:20-alpine AS builder

WORKDIR /app

# 分层缓存依赖
COPY package.json package-lock.json* ./
RUN npm install --registry=https://registry.npmmirror.com

COPY . .

# 工程师端部署在 /engineer/ 子路径下
# 跳过 vue-tsc 类型检查（CI 中单独做），只跑 Vite 构建
RUN npx vite build --base /engineer/

# 阶段2: Nginx 静态服务
FROM nginx:alpine

# 复制构建产物到子目录（供主 nginx 合并使用，或自身独立运行）
COPY --from=builder /app/dist /usr/share/nginx/html

# SPA nginx 配置
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
