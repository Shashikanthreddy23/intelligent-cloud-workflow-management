# No-cost live dashboard

The Firebase site is static. To show real readings without paying for a cloud backend, run the Flask/Docker backend on your PC and expose it with a temporary Cloudflare Quick Tunnel.

## Start the live stack

1. Start Docker Desktop and wait until its engine is running.
2. From the project folder, double-click `start_live_demo.cmd`.
3. Keep its window open. It starts Docker Compose, the autoscaler, and Cloudflare Tunnel.
4. Copy the temporary `https://...trycloudflare.com` URL printed by cloudflared.
5. Copy the API access key printed near the top of that same window.
6. Open `https://mini-project-0021.web.app/dashboard.html`.
7. Expand **Connect live backend**, enter the tunnel URL and access key, then select **Connect**.

The dashboard will poll real backend metrics every three seconds. Workflow submission and normal/burst load controls use the Flask API. Docker replica changes require Docker Desktop and the autoscaler window to remain running.

## Important

- Keep the API access key private. The dashboard saves it in that browser's local storage.
- The Quick Tunnel URL and API key change each time the launcher is restarted; connect again with the new values.
- Keep the launcher window open while using the live dashboard. Closing it stops the tunnel; stopping Docker Desktop stops the backend and autoscaler.
- This exposes your local demo service to the internet. Share the URL and access key only with people you trust.
- Cloudflare Quick Tunnels are temporary and have no uptime guarantee. Your PC and internet connection must remain on.
- This uses Firebase Hosting, Docker Desktop, and Cloudflare's free Quick Tunnel; it does not deploy a paid Cloud Run service.
- If Docker Desktop is unavailable, the Firebase dashboard continues to work in simulated demo mode.
