# 1. Complete SDV Architecture

```mermaid
flowchart TB
    
    subgraph Vehicle["The Vehicle Edge (QEMU VM on Windows)"]
        direction LR
        FeederCAN["FeederCAN Hardware Interface"]
        KuksaBroker["Kuksa Databroker"]
        VelocitasApp["Velocitas Telemetry App"]
        
        FeederCAN -->|1. VSS Format| KuksaBroker
        KuksaBroker -->|2. gRPC Updates| VelocitasApp
    end

    subgraph Cloud["The Cloud Backend (Nvidia Jetson)"]
        direction LR
        Ngrok(("Ngrok Secure Tunnel"))
        FastAPI["FastAPI Python API"]
        Postgres[("PostgreSQL Database")]
        
        Ngrok -->|4. Routes Traffic| FastAPI
        FastAPI <-->|5. Read/Write| Postgres
    end
    
    %% Cross Domain Connection
    VelocitasApp -->|3. Sends Telemetry Payload over the Internet| Ngrok
```

## Component Explanations

### The Cloud Backend (Nvidia Jetson)
* **FastAPI Python API:** The core web server that validates security tokens from the car and processes incoming telemetry data.
* **PostgreSQL Database:** The permanent storage where all historical car data is saved.
* **Ngrok Secure Tunnel:** Provides a public HTTPS URL so the car can connect to the local Jetson cluster from anywhere in the world over the internet.

### The Vehicle Edge (QEMU VM on Windows)
* **FeederCAN:** Hardware interface that reads raw electrical signals from the car's sensors and translates them.
* **Kuksa Databroker:** The "Brain" of the car holding its live state (e.g., current speed, battery level) in memory.
* **Velocitas Telemetry App:** Our custom Python application that continuously reads data from the Broker and sends it to the Cloud.
