# Cloud migration guide: replace the Jetson hub with a cloud server (first-time users)

Goal: `vehicle -> cloud -> phone`. The hub (MQTT, API, hawkBit, registry, Symphony, database, HTTPS) runs on a cloud server that is always on.
Your Jetson/laptop is only a workshop: build, sign, upload. After you upload, they can be off.

Placeholders you replace: `hub.yourdomain.com` (your domain), `<SERVER-IP>` (the server's static IP), `<KEYFILE>` (the SSH key file you download).
Never paste passwords, keys or the contents of `.env` or `*.sdv.conf` into chats or documents.
Do NOT touch the Seagate drive for any of this.

Prices (approximate, check before paying): Lightsail Mumbai 8 GB about $44 (about Rs 4,200) a month, plus about 18% GST; static IP free while attached; domain about Rs 700-1,200 a year.

---------------------------------------------------------------------------------------------------------
## Part A. One-time cloud set-up (about 1 to 2 hours)

### A1. Account and budget alert
1. Create an AWS account (aws.amazon.com), verify identity and payment. Use an email you control and turn on multi-factor sign-in.
2. In the console open Billing, Budgets, create a monthly cost budget (for example Rs 6,000) with an email alert at 80%.
3. Open Lightsail (search "Lightsail" in the console search bar).

### A2. Create the server (Lightsail)
1. Lightsail, Instances, Create instance.
2. Region: **Asia Pacific (Mumbai) ap-south-1**.
3. Platform: Linux/Unix. Blueprint: **OS Only, Ubuntu 22.04 LTS** (not an app image).
4. SSH key: keep the default key and **download it** (a `.pem` file). Keep it safe: it is the key to the server.
5. Enable **automatic snapshots** (daily).
6. Plan: **8 GB RAM, 2 vCPU, 160 GB** (about $44). Name it `sdv-hub`. Create.

### A3. Static IP and firewall
1. Lightsail, Networking, Create static IP, attach it to `sdv-hub`, name it. Write down the IP (`<SERVER-IP>`). It is free while attached.
2. Instance, Networking tab, IPv4 Firewall rules. Keep only:
   - SSH TCP 22: restrict to **your own IP** (add "Restrict to IP address").
   - HTTP TCP 80 and HTTPS TCP 443: from anywhere.
   Delete everything else. Nothing else should be open (no 5432, 1883, 5000, 8081...).

### A4. Domain name
1. Buy a domain from any registrar (for example Namecheap, GoDaddy, or Route 53). About Rs 700-1,200 a year.
2. Add a DNS record: type **A**, name `hub` (so `hub.yourdomain.com`), value `<SERVER-IP>`, TTL 300.
3. Wait 5 to 30 minutes, then check from your laptop: `nslookup hub.yourdomain.com` shows `<SERVER-IP>`.

### A5. Connect to the server
From the Jetson (or any Linux/Mac; on Windows use PowerShell with OpenSSH):
```bash
chmod 600 <KEYFILE>
ssh -i <KEYFILE> ubuntu@<SERVER-IP>
```
Answer `yes` to the fingerprint question. You are now typing on the cloud server.

### A6. Prepare the server (run on the server)
```bash
sudo apt update && sudo apt -y upgrade
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu
sudo timedatectl set-timezone Asia/Kolkata
exit
```
Reconnect with `ssh -i <KEYFILE> ubuntu@<SERVER-IP>` (so the docker group applies), then check `docker run --rm hello-world`.

---------------------------------------------------------------------------------------------------------
## Part B. Install the hub on the cloud

### B1. Copy the hub files from the Jetson (run on the Jetson)
The secrets file, vehicle credentials and local passwords are **not** copied; the cloud gets fresh ones.
```bash
ssh -i <KEYFILE> ubuntu@<SERVER-IP> "mkdir -p ~/sdv-platform/hub ~/sdv-platform/vehicle/releases ~/sdv-platform/bundles"
rsync -av -e "ssh -i <KEYFILE>" --exclude .env --exclude mosquitto/passwd --exclude vehicles --exclude demo-logs --exclude __pycache__ --exclude assistant/assistant.log ~/sdv-platform/hub/ ubuntu@<SERVER-IP>:~/sdv-platform/hub/
rsync -av -e "ssh -i <KEYFILE>" ~/sdv-platform/vehicle/releases/ ubuntu@<SERVER-IP>:~/sdv-platform/vehicle/releases/
```
The files `hub/docker-compose.cloud.yml` and `hub/caddy/Caddyfile.cloud` are the cloud settings (domain and HTTPS). They are copied with the rest.

### B2. Change the app image names to your domain (run on the Jetson, before B1, or on the server after it)
The release manifests contain the old Tailscale name. Replace it (use your real domain):
```bash
cd ~/sdv-platform/vehicle/releases
grep -rl "hub.example.com" . | xargs sed -i 's/ubuntu\.example\.ts\.net/hub.yourdomain.com/g'
```
Do the same in the Yocto layer for the next OS image: `~/sdv-platform/yocto/meta-sdv-kle/recipes-sdv/sdv-platform/files/*.json`.

### B3. First start (run on the server)
```bash
cd ~/sdv-platform/hub
./scripts/init-hub.sh hub.yourdomain.com
```
This creates a new `.env` with fresh random secrets and the MQTT password file. Save a copy of `.env` somewhere safe and offline (a password manager).
Do not share it.
```bash
docker compose -f docker-compose.yml -f docker-compose.cloud.yml up -d --build
./scripts/hawkbit-setup.sh
docker compose ps
```
The first build takes several minutes. Then check from your laptop's browser: `https://hub.yourdomain.com/api/v1/healthz` should answer (with a padlock).
If the certificate fails, check that DNS points at the server and ports 80 and 443 are open.

Leave `ASSISTANT_URL` in `.env` empty for now. The AI health text then falls back to the fixed-rule text (the rest works). You can point it at a model later.

### B4. Fresh accounts
The cloud database starts empty. The first admin login uses `ADMIN_EMAIL` and `ADMIN_PASSWORD` from the cloud `.env`.
Create owner accounts again in the fleet console (Owners page, invitation code). Old sign-ins are invalid because the signing secret is new.

### B5. Register Symphony (on the server)
```bash
cd ~/sdv-platform/hub && ./scripts/symphony-setup.sh APM-DBW-01
```
Run this again whenever the symphony container restarts (it keeps state in memory).

---------------------------------------------------------------------------------------------------------
## Part C. Move the vehicle and the app

### C1. Upload the app images (run on the Jetson)
Open a tunnel to the cloud registry (leave this terminal open). The tunnel uses local port 5001 so it does not clash with the Jetson's own registry on 5000:
```bash
ssh -i <KEYFILE> -N -L 5001:127.0.0.1:5000 ubuntu@<SERVER-IP>
```
In a second terminal, copy every image and tag from the Jetson registry to the cloud:
```bash
for repo in $(curl -s http://127.0.0.1:5000/v2/_catalog | python3 -c 'import json,sys; print(" ".join(json.load(sys.stdin)["repositories"]))'); do
  for tag in $(curl -s http://127.0.0.1:5000/v2/$repo/tags/list | python3 -c 'import json,sys; print(" ".join(json.load(sys.stdin).get("tags") or []))'); do
    docker pull localhost:5000/$repo:$tag && docker tag localhost:5000/$repo:$tag localhost:5001/$repo:$tag && docker push localhost:5001/$repo:$tag
  done
done
curl -s https://hub.yourdomain.com/v2/_catalog
```
The last command must list the repositories.
For new builds later, push to `localhost:5001/sdv/...` while the tunnel is open.

### C2. Create the vehicle's new settings (on the server)
```bash
cd ~/sdv-platform/hub && ./scripts/add-vehicle.sh APM-DBW-01
```
This writes `vehicles/APM-DBW-01.sdv.conf` (it contains secrets: do not print or paste it).
Copy it to your laptop over SSH (`scp -i <KEYFILE> ubuntu@<SERVER-IP>:~/sdv-platform/hub/vehicles/APM-DBW-01.sdv.conf .`) and then to the vehicle by USB or `scp`, never over plain HTTP.

### C3. Switch the vehicle (on the vehicle, as root)
Keep a backup of the old file first, then install the new one and restart:
```bash
cp /data/etc/sdv/sdv.conf /data/etc/sdv/sdv.conf.old-jetson
# put the new file at /data/etc/sdv/sdv.conf, then:
chmod 600 /data/etc/sdv/sdv.conf
systemctl restart sdv-uplink sdv-ota-agent sdv-diag-agent sdv-apps
kanto-cm list; journalctl -u sdv-uplink -n 20 --no-pager
```
In the fleet console or `https://hub.yourdomain.com/api/...` the vehicle shows **online** within a minute.
If any app container is missing and tries to pull from the old name, publish the app releases again (Part D); new OS images carry the new name.

### C4. Owner app
On the app's sign-in screen change the address to `https://hub.yourdomain.com`, then sign in with the new owner account.

---------------------------------------------------------------------------------------------------------
## Part D. Publishing updates later (laptop/Jetson can be off afterwards)

1. Build and sign on your own machine as today (apps with `build-images.sh`, OS bundles with the Yocto steps). Signing keys stay on your machine, never on the cloud.
2. Upload apps with the registry tunnel (C1). Upload an OS bundle:
```bash
scp -i <KEYFILE> sdv-rauc-bundle-minimal-vX.Y.Z.raucb ubuntu@<SERVER-IP>:~/sdv-platform/bundles/
```
3. Roll out from anywhere (log in with SSH, then run the existing scripts; they read the cloud `.env`):
```bash
ssh -i <KEYFILE> ubuntu@<SERVER-IP>
cd ~/sdv-platform/hub
./scripts/symphony-deploy.sh APM-DBW-01 cockpit 1.0.5
./scripts/release.sh --vid APM-DBW-01 --name leda-os --version X.Y.Z --os ~/sdv-platform/bundles/sdv-rauc-bundle-minimal-vX.Y.Z.raucb
```
The cloud holds the update. The vehicle downloads it the next time it is online, and the owner approves.

---------------------------------------------------------------------------------------------------------
## Part E. Backups and care
- Lightsail automatic snapshots (daily) are on from A2.
- Nightly database copy (run once to test, then schedule with `crontab -e`):
```bash
cd ~/sdv-platform/hub && docker compose exec -T postgres pg_dump -U sdv sdv | gzip > ~/backup-$(date +%F).sql.gz
```
- Keep a copy of `.env` and your SSH key offline.
- Update the server monthly: `sudo apt update && sudo apt -y upgrade`, then reboot if asked. Docker restarts the hub by itself.
- Check the Billing page weekly.

## Part F. Cut-over checklist and rollback
Before switching the demo vehicle for real:
- [ ] `https://hub.yourdomain.com/api/v1/healthz` answers with a padlock
- [ ] Registry lists the repositories (C1)
- [ ] Owner account works in the app
- [ ] Vehicle shows online; live data in the app; one small update (cockpit) completes
- [ ] Snapshot taken and `.env` saved offline
Rollback: put `/data/etc/sdv/sdv.conf.old-jetson` back as `sdv.conf`, restart the four services, and start the Jetson hub (`start-demo.sh`).

## Part G. Problems
| Symptom | Likely cause | Fix |
|---|---|---|
| Certificate error | DNS not pointing at the server yet, or port 80/443 closed | Check `nslookup`, check Lightsail firewall |
| `healthz` times out | Containers not up | On the server: `docker compose ps`, `docker compose logs caddy` |
| Vehicle offline | Old settings or wrong credentials | Re-create with `add-vehicle.sh`, restart services |
| Registry listing empty | Images not uploaded | Repeat C1 |
| AI text is basic | No assistant attached | Expected for now |
| Unexpected bill | Server left on, extra snapshots, GPU/build server not deleted | Check Billing, delete unused resources |

## Part H. To stop all charges
Delete the Lightsail instance, static IP and snapshots, and cancel the domain renewal.
