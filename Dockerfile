FROM node:24.14.1-bookworm-slim AS client
WORKDIR /ui
COPY src/frontend/package*.json ./
RUN npm ci
COPY src/frontend/ ./
COPY src/model/bundles/deep160-v1/manifest.json /model/bundles/deep160-v1/manifest.json
RUN npm run build

FROM mcr.microsoft.com/dotnet/sdk:11.0.101 AS server
WORKDIR /src/backend
COPY src/backend/Svvi.AnimalClassifier.Api.csproj ./
RUN dotnet restore --use-current-runtime
COPY src/backend/ ./
COPY src/model/bundles/deep160-v1/ ../model/bundles/deep160-v1/
COPY --from=client /ui/dist /ui/dist
RUN dotnet publish --no-restore --use-current-runtime --no-self-contained -c Release -o /publish -p:FrontendDist=/ui/dist

FROM mcr.microsoft.com/dotnet/aspnet:11.0.1
WORKDIR /app
COPY --from=server /publish/ ./
USER $APP_UID
EXPOSE 8080
ENTRYPOINT ["dotnet", "Svvi.AnimalClassifier.Api.dll"]
