FROM node:20-alpine AS build

ARG VITE_TURNSTILE_SITE_KEY=""
ENV VITE_TURNSTILE_SITE_KEY=${VITE_TURNSTILE_SITE_KEY}

WORKDIR /app
COPY fashion-ai-sales/apps/frontend/package*.json ./
RUN npm ci
COPY fashion-ai-sales/apps/frontend ./
RUN npm run build

FROM nginx:1.27-alpine
COPY fashion-ai-sales/apps/frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
