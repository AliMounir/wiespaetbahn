#!/usr/bin/env bash
# Einmalige Einrichtung der WieSpätBahn-API auf Azure Container Apps (Verbrauchsplan, Freikontingent).
#
# Voraussetzungen: Azure CLI, `az login` mit dem Azure-for-Students-Konto, Image öffentlich in GHCR.
# Aufruf:  IMAGE=ghcr.io/<github-user>/wiespaetbahn-api:latest ./infra/azure/deploy.sh
# Danach aktualisiert GitHub Actions nur noch das Image (siehe docs/RUNBOOK.md).
set -euo pipefail

RG="${RG:-wiespaetbahn-rg}"
LOCATION="${LOCATION:-westeurope}"     # Studenten-Abos erlauben nicht jede Region; Fehlermeldung nennt die erlaubten
ENV_NAME="${ENV_NAME:-wiespaetbahn-env}"
APP="${APP:-wiespaetbahn-api}"
IMAGE="${IMAGE:?Bitte IMAGE setzen, z. B. ghcr.io/<github-user>/wiespaetbahn-api:latest}"
ALLOWED_ORIGINS="${ALLOWED_ORIGINS:-http://localhost:3000}"

echo "→ Erweiterung und Ressourcenanbieter"
az extension add --name containerapp --upgrade --only-show-errors
az provider register --namespace Microsoft.App --wait

echo "→ Ressourcengruppe $RG ($LOCATION)"
az group create --name "$RG" --location "$LOCATION" --output none

echo "→ Umgebung $ENV_NAME ohne Log Analytics (Log-Speicher ist der typische versteckte Kostenpunkt)"
az containerapp env create --name "$ENV_NAME" --resource-group "$RG" --location "$LOCATION" \
  --logs-destination none --output none

echo "→ Container App $APP: skaliert auf 0, höchstens 1 Replikat (ein viraler Moment macht sie langsam, nicht teuer)"
FQDN=$(az containerapp create --name "$APP" --resource-group "$RG" --environment "$ENV_NAME" \
  --image "$IMAGE" --target-port 8000 --ingress external \
  --cpu 0.5 --memory 1.0Gi --min-replicas 0 --max-replicas 1 \
  --env-vars ALLOWED_ORIGINS="$ALLOWED_ORIGINS" RATE_LIMIT_PER_MINUTE=60 \
  --query properties.configuration.ingress.fqdn --output tsv)

echo "✓ Fertig: https://$FQDN/health  (erster Aufruf nach Leerlauf braucht ein paar Sekunden)"
