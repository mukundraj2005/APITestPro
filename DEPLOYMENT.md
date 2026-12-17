# APITestPro — Public Demo Deployment

This package is prepared for deployment as a portfolio/demo website on Render.

## What's configured

- `render.yaml` defines a Python web service, health check, Gunicorn start command, and public-demo setting.
- `Procfile` provides an equivalent production start command for other Python hosts.
- `APITESTPRO_PUBLIC_DEMO=true` limits outbound API testing to APITestPro's built-in `/mock/` routes. This is important because the application is public and does not include user authentication. It prevents the website from acting as an open server-side request proxy.
- The destructive `/api/reset` endpoint is disabled in public demo mode.
- Public write routes have per-client and aggregate rate limits; public batches are capped at 10 test cases.
- The app has a `/healthz` health endpoint and a 256 KB request-size limit.
- TLS certificate verification is enabled for normal local development requests.

## Deploy using GitHub + Render

1. Extract this project folder.
2. Create a new GitHub repository (for example, `apitestpro-demo`) and push the contents of this folder to the repository root. Do not upload the ZIP file as the repository contents.
3. In Render, choose **New → Blueprint** or create a new **Web Service** connected to the repository. Render will detect `render.yaml` if using Blueprint.
4. Confirm the service uses the included `render.yaml` settings and deploy.
5. After a successful deployment, Render provides a public `https://<service-name>.onrender.com` URL. Open that URL and test `/healthz` and the dashboard.

If configuring the service manually, use:

- Runtime: Python 3
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT main:app`
- Environment variable: `APITESTPRO_PUBLIC_DEMO=true`
- Health check path: `/healthz`

## Demo-mode limitation

The public portfolio instance intentionally supports the built-in mock APIs only. Arbitrary external API URLs are blocked in this public deployment. The full external-API testing feature remains available when running the project locally with `APITESTPRO_PUBLIC_DEMO` unset.

The included SQLite demo database is stored on the host's filesystem. On free hosting, local filesystem data may reset when the service is rebuilt or restarted; this package is intended as a portfolio demonstration, not a multi-user production service. Do not enter real API keys, passwords, or private data into a public demo.

## Local run

```bash
pip install -r requirements.txt
python main.py
```

Open `http://localhost:5000`. Leave `APITESTPRO_PUBLIC_DEMO` unset for the local full-featured mode.

