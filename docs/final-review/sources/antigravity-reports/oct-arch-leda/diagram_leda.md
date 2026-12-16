# 3. How Eclipse Leda OS Works Internally

```mermaid
flowchart LR

    subgraph Physical["Physical Storage"]
        direction TB
        Boot["EFI Boot Partition"]
        RootA["Rootfs Partition A (Active)"]
        RootB["Rootfs Partition B (Standby)"]
        Data["/data Partition"]
    end

    subgraph OS["Eclipse Leda Operating System"]
        direction TB
        SystemD["Systemd"]
        RAUC["RAUC A/B Updater"]
        KantoDeployer["Kanto Auto-Deployer"]
        Containerd["Containerd Engine"]
    end

    Boot -->|1. Loads OS| RootA
    RootA --- OS
    
    SystemD -->|2. Starts Services| RAUC
    SystemD -->|2. Starts Services| Containerd
    SystemD -->|2. Starts Services| KantoDeployer
    
    RAUC -.->|3. Writes Updates| RootB
    KantoDeployer -->|4. Reads JSON| Data
    KantoDeployer -->|5. Instructs Engine| Containerd
```

## System Architecture Explanation

### The Physical Partitions
* **EFI Boot:** The bootloader that physically starts the computer and points it to the Active partition.
* **Rootfs Partition A & B:** Eclipse Leda uses a dual-partition setup. The car actively runs on Partition A, while Partition B remains hidden and empty as a standby.
* **/data Partition:** A persistent storage area that doesn't get erased during OS updates, used to store user files and App manifests.

### The OS Services
* **Systemd:** The very first process that boots up and turns on all the background services.
* **RAUC (Robust Auto-Update Controller):** Handles aerospace-grade Over-The-Air OS updates. It securely downloads a new OS image from the cloud, writes it to the Standby Partition (B), and safely swaps the active partition on the next reboot.
* **Kanto Auto-Deployer:** A background service that constantly watches the `/data/var/containers/manifests` folder for new JSON files.
* **Containerd Engine:** The underlying container runtime (like Docker) that the Auto-Deployer commands to pull and execute the vehicle apps.
