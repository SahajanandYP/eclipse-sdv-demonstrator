# Vehicle 1 setup (vehicle computer with VMware)

Vehicle id: APM-DBW-01. Do NOT run the old laptop VM at the same time (same id, they would disconnect each other).

## 1. Create the VM
1. Copy `sdv-vehicle1-v*.vmdk` from the hard disk to the vehicle computer's internal disk (do not run it from USB).
2. VMware: New virtual machine > Custom > "I will install the OS later" > Linux, Other Linux 5.x 64-bit.
3. 4 processors, 4 GB memory (more cores help the cockpit display).
4. Disk: "Use an existing virtual disk", pick the vmdk. It must be attached as **SATA** (VM Settings if needed;
   remove any other disk). Keep the format if asked.
5. VM Settings > Options > Advanced > Firmware: **UEFI** (Secure Boot off).
6. Network adapter: NAT (or Bridged), connected. The computer needs internet that allows Tailscale
   (phone hotspot works; the college Wi-Fi does not).
7. USB controller: USB 3.1/2.0 compatibility. Plug in the PEAK PCAN-USB, then VM > Removable Devices >
   PEAK > Connect.

## 2. First boot
Log in as `root` with the same password as before. Check:

    rauc status; df -h /data; ip link show can0

## 3. Connect to the hub (once)
On the Jetson (same hotspot; replace <JETSON-IP> with its address; the file contains passwords, so the
server stops by itself after 5 minutes):

    cd ~/sdv-platform/hub/vehicles && timeout 300 python3 -m http.server 8765 --bind <JETSON-IP>

On the vehicle VM:

    mkdir -p /data/etc/sdv && python3 -c "import urllib.request as u; u.urlretrieve('http://<JETSON-IP>:8765/APM-DBW-01.sdv.conf','/data/etc/sdv/sdv.conf')" && chmod 600 /data/etc/sdv/sdv.conf && reboot

Press Ctrl+C on the Jetson once downloaded.

## 4. Apps
The apps download from the hub on first boot (internet needed; allow 10-20 minutes on a hotspot, it retries by
itself). All current versions are in the image, nothing has to be sent from the hub.

    kanto-cm list

Wanted Running: databroker, can-feeder 1.0.1, vehicle-gateway 1.1.0, cockpit 1.0.4, opensovd 0.1.1.
The cockpit takes over the screen: **Space** opens the console, **both Shift keys** return.

The simulator is NOT installed on the real vehicle, so what you see is always real data. For a bench demo only:
`./scripts/symphony-deploy.sh APM-DBW-01 can-sim 1.0.1` (after `symphony-setup.sh`).

## 5. CAN check

    candump -n 10 can0,12910109:1FFFFFFF

Dashboard "CAN source" must show `pcan`. Decoding follows APM DBW Interface Definitions v1.0:
byte 0 gear (00 Neutral, shown as P; 01 Forward; 03 Reverse), bytes 2-3 steering x0.1 deg, byte 5 battery %,
bytes 6-7 speed x0.01 m/s. Throttle and brake are not in this message and read 0.
If the battery reads double the vehicle's own indicator (the DBC file says half-percent), add the line
`BATTERY_SCALE=0.5` to /data/etc/sdv/sdv.conf and run:
`for i in $(kanto-cm list | awk -F'|' '/can-feeder/{print $1}'); do kanto-cm remove $i -f; done; systemctl restart sdv-apps`

## 6. OS updates
Send the **minimal** bundle (smaller download). Install needs: CAN data present, Neutral, standing, battery 30 % or more.
