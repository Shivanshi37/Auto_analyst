# Frontend: build the React app, then serve it with nginx.
FROM node:22-alpine AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# nginx (below) adds the API key, so the app must not ask the user for one.
ENV VITE_KEY_AT_PROXY=true
RUN npm run build

FROM nginx:1.27-alpine
# The nginx image fills in ${AUTO_ANALYST_API_KEY} from the environment
# when the container starts and writes the result to conf.d/.
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /web/dist /usr/share/nginx/html
EXPOSE 80
