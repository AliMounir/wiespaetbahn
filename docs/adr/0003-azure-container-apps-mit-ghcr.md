# ADR 0003: Azure Container Apps (Verbrauchsplan) mit Image aus GHCR

**Status:** zurückgestellt am 07.12.2026, abgelöst durch [ADR 0004](0004-api-auf-vercel-ohne-lightgbm.md). Image und `infra/azure/deploy.sh` bleiben als Alternative erhalten. · 06.12.2026

**Kontext:** Die API soll dauerhaft kostenlos laufen. Das Projekt soll außerdem Azure-Erfahrung zeigen. Verfügbar ist ein Azure-for-Students-Konto ohne Kreditkarte.

**Entscheidung:**
- **Plattform:** Azure Container Apps im Verbrauchsplan mit min. 0 und max. 1 Replikat, ohne Log Analytics.
- **Image:** liegt in GitHub Container Registry statt in Azure Container Registry (die kostet).
- **Deployment:** GitHub Actions meldet sich per OIDC an, ohne gespeichertes Passwort. Die Rechte gelten nur für die eine Ressourcengruppe.
- **Artefakte:** Modell und Serving-Datenbank (zusammen ~19 MB) kommen als Release-Assets ins Image, nicht ins Git.

**Folgen:**
- Kosten 0 € im Freikontingent.
- Nach Leerlauf gibt es einen Kaltstart von ein paar Sekunden.
- Ohne Log Analytics gibt es keine durchsuchbaren Logs. Das Zugriffsprotokoll geht nur nach stdout.
- Einschränkung: Viele Uni-Konten verbieten App-Registrierungen. Dann wird manuell ausgerollt (siehe RUNBOOK).
