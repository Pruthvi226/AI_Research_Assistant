# M5 CPU engineering preview

Use the existing Flask API and React build. Optional research code and external model weights stay outside the API container. The upgrade branch runs both backend CI and a connected production build against isolated, keyless storage. [Hosted CI verification](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/46194345857)

## Reproduce the verification

```sh
python -m pip install -r backend/requirements_docker.txt
python scripts/upgrade_baseline.py verify
python scripts/make_test_pdf.py
python scripts/upgrade_baseline.py serve
```

In a second terminal run the frontend.

```sh
cd frontend
npm ci
npm audit --audit-level=high
npm test
npm run lint
REACT_APP_API_URL=http://127.0.0.1:5011 npm run build
npx playwright install --with-deps chromium
E2E_CONNECTED=true E2E_LAB=true npm run test:e2e
```

The hosted checks cover keyless application smoke, document upload and grounded retrieval, Lab corpus workflows and owned figure access. Review the [acceptance evidence](ACCEPTANCE.md) for remaining gaps.

## Deploy and roll back

Use the existing supported environment described in [production operations](../../PRODUCTION.md). In a staging host with Docker, validate the Compose config, build both images, and check readiness, authenticated document access and deletion against a disposable volume. Complete these checks before deployment. Preserve a private, verified SQLite and asset backup before upgrading an active persistent environment.

The registry is experimental and off by default. Omit `LAB_MODEL_REGISTRY` and keep `LAB_RESEARCH_ENABLED` disabled in the CPU preview. Roll back by redeploying the last verified application revision with the same persistent volume. Verify health, authenticated document access and known-answer retrieval afterward. Storage restore requires an operator to verify a previously saved backup in isolation before replacing any active data.

The CPU Compose images and keyless reverse-proxy smoke passed in disposable hosted CI. Hosted deployment, complete retention, multi-process deletion, full monitoring and final scientific sign-off remain outside the verified preview.
