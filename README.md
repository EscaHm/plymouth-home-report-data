# Escapology Home — Plymouth Home Report automated data feed

A free public JSON feed for the existing Shopify heatmap. The report starts with the **October 2026** verified edition from the provided Land Registry full-year CSVs.

## START HERE — simple Mac setup

1. Install [GitHub Desktop](https://desktop.github.com/) and sign in with your GitHub account.
2. Unzip the **GitHub-ready** archive. Keep the extracted `plymouth-home-report-github-ready` folder intact; it already contains a Git repository, including a hidden `.git` folder.
3. In GitHub Desktop, choose **File → Add Local Repository → Choose**, choose that exact extracted folder, then **Add Repository**. If GitHub Desktop shows a 'Create a repository here' prompt, you selected the wrong folder; select the extracted `plymouth-home-report-github-ready` folder itself.
4. Click **Publish repository**. Set the repository name to **`plymouth-home-report-data`**, make sure **Keep this code private is UNCHECKED**, and click **Publish Repository**.
5. Use **Repository → View on GitHub**. In your new repository go to **Settings → Pages**, set **Source** to **GitHub Actions** (NOT 'Deploy from a branch'). Do not create a new workflow from any template.
6. In **Settings → Actions → General → Workflow permissions**, select **Read and write permissions**, if available, and click Save. The updater needs to save new aggregate data; no Shopify token is needed.
7. Go to **Actions → Update Plymouth Home Report → Run workflow → Run workflow** (branch `main`). Wait for the run to show a **green tick**. If GitHub initially asks to enable workflows, approve that first.
8. Verify your public data link at `https://YOUR-USERNAME.github.io/plymouth-home-report-data/plymouth-home-report-data.json`. Replace YOUR-USERNAME with your GitHub username. It should show JSON containing `"land_registry_release": "2026-10"` for the current example.
9. **Only after that link works**, change the Shopify section `sections/plymouth-home-report.liquid`: replace `{{ 'plymouth-home-report-data.json' | asset_url }}` in the `data-feed-url` attribute with the exact HTTPS link above. Keep the map code and design unchanged. Test the live page.

After this one-time connection, the workflow checks for new data daily and automatically publishes only verified new editions. No further Shopify file edits or manual CSV downloads are required.

## What to expect

* Checks once daily at 10:43 UTC (GitHub scheduled runs may be delayed).
* Downloads official full-year Land Registry CSVs only when an updated official release month is detected.
* Computes rolling 12-month median sold prices and sales counts for PL1–PL9 within the **PLYMOUTH post town** (not the City Council boundary); categories A and property types D/S/T/F.
* Validates each postcode and the number of reported transactions, saves the aggregate JSON and **explicitly deploys it to GitHub Pages**, avoiding a GitHub Pages limitation on builds triggered by automation commits.
* If an update fails validation, the existing public feed remains in place; the workflow shows a red failure in Actions, requiring attention.
* October 2026 is the seeded edition; older August and September editions are included.

## Important

- This is not connected to your Shopify site until Step 9 is completed. Keep the current Shopify data asset as a fallback.
- The public GitHub repository contains only scripts and **aggregated postcode data**, not address-level transactions or any Shopify passwords/API keys.
- Latest transaction months are incomplete and price changes reflect differences in recorded medians, not like-for-like property values.
- Check Actions occasionally for failures; external data formats or GitHub policies may change.
- Do not add Shopify API credentials to the repository.
- Monthly data processing and GitHub Pages usage are subject to GitHub's current usage limits and data source availability.

Contains HM Land Registry data © Crown copyright and database right 2021. Licensed under the Open Government Licence v3.0.
Official source: https://www.gov.uk/government/statistical-data-sets/price-paid-data-yearly-file
