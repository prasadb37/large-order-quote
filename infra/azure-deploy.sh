#!/usr/bin/env bash
# One-time Azure setup for the Large Order Quote microservices.
# Run in Azure Cloud Shell (Bash), which already has the az CLI and is free.
# Free-tier choices:
#   Container Apps (Consumption)  -> monthly free grant, scale to zero when idle
#   PostgreSQL Flexible B1MS      -> 12 months free with a free account
#   Cosmos DB for MongoDB         -> free-tier discount (one per subscription)
#   Container Registry            -> free 12 months on the free account
#   Static Web Apps (Free plan)   -> Angular frontend (optional)
# DELETE everything when done:  az group delete -n rg-loq --yes
set -euo pipefail

LOCATION=southeastasia
RG=rg-loq
SUFFIX=$RANDOM                       # Azure resource names must be globally unique
ACR=acrloq$SUFFIX
PG=pg-loq-$SUFFIX
COSMOS=cosmos-loq-$SUFFIX
ENV=cae-loq
PG_ADMIN=loqadmin
PG_PASSWORD="ChangeMe-$(openssl rand -hex 6)!"

az group create -n $RG -l $LOCATION

echo "== Container registry"
az acr create -g $RG -n $ACR --sku Standard --admin-enabled true

echo "== PostgreSQL Flexible Server (Burstable B1MS)"
az postgres flexible-server create -g $RG -n $PG -l $LOCATION \
  --tier Burstable --sku-name Standard_B1ms --storage-size 32 --version 16 \
  --admin-user $PG_ADMIN --admin-password "$PG_PASSWORD" \
  --public-access 0.0.0.0 --yes          # 0.0.0.0 = allow Azure services only
az postgres flexible-server db create -g $RG -s $PG -d quotes

echo "== Cosmos DB for MongoDB (free tier)"
az cosmosdb create -g $RG -n $COSMOS --kind MongoDB --server-version 4.2 \
  --enable-free-tier true --default-consistency-level Session
MONGO_URL=$(az cosmosdb keys list -g $RG -n $COSMOS --type connection-strings \
  --query "connectionStrings[0].connectionString" -o tsv)

echo "== Build images in ACR (no local Docker needed)"
az acr build -r $ACR -t estimation-service:latest services/estimation-service
az acr build -r $ACR -t quote-service:latest services/quote-service
ACR_USER=$(az acr credential show -n $ACR --query username -o tsv)
ACR_PASS=$(az acr credential show -n $ACR --query "passwords[0].value" -o tsv)

echo "== Container Apps environment"
az extension add --name containerapp --upgrade -y
az containerapp env create -g $RG -n $ENV -l $LOCATION

echo "== estimation-service (internal only: not reachable from the internet)"
az containerapp create -g $RG -n estimation-service --environment $ENV \
  --image $ACR.azurecr.io/estimation-service:latest \
  --registry-server $ACR.azurecr.io --registry-username $ACR_USER --registry-password $ACR_PASS \
  --target-port 8001 --ingress internal --min-replicas 0 --max-replicas 2 \
  --cpu 0.25 --memory 0.5Gi \
  --secrets mongo-url="$MONGO_URL" --env-vars MONGO_URL=secretref:mongo-url

ESTIMATION_FQDN=$(az containerapp show -g $RG -n estimation-service \
  --query properties.configuration.ingress.fqdn -o tsv)

echo "== quote-service (public)"
DB_URL="postgresql+psycopg2://$PG_ADMIN:$PG_PASSWORD@$PG.postgres.database.azure.com:5432/quotes?sslmode=require"
az containerapp create -g $RG -n quote-service --environment $ENV \
  --image $ACR.azurecr.io/quote-service:latest \
  --registry-server $ACR.azurecr.io --registry-username $ACR_USER --registry-password $ACR_PASS \
  --target-port 8000 --ingress external --min-replicas 0 --max-replicas 3 \
  --cpu 0.25 --memory 0.5Gi \
  --secrets database-url="$DB_URL" \
  --env-vars DATABASE_URL=secretref:database-url ESTIMATION_SERVICE_URL=https://$ESTIMATION_FQDN

QUOTE_FQDN=$(az containerapp show -g $RG -n quote-service \
  --query properties.configuration.ingress.fqdn -o tsv)

echo ""
echo "Done. Swagger UI: https://$QUOTE_FQDN/docs"
echo "ACR name (set as GitHub variable ACR_NAME): $ACR"
echo "Postgres password (save it somewhere safe): $PG_PASSWORD"
