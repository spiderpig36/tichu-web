FROM node:22-alpine AS build

WORKDIR /app

COPY tichu-web/frontend/package.json tichu-web/frontend/package-lock.json /app/
RUN npm ci

COPY tichu-web/frontend /app
ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

FROM nginx:1.29-alpine
COPY tichu-web/frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
