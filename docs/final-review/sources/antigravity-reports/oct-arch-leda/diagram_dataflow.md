# 2. Component-by-Component Data Flow

```mermaid
flowchart LR
    
    subgraph CarHardware["Physical Car"]
        direction TB
        A[Gas Pedal]
        B[CAN Bus Sensor]
    end

    subgraph VehicleEdge["The Vehicle Edge"]
        direction TB
        C[FeederCAN Interface]
        D[Kuksa Databroker]
        E[Velocitas Telemetry App]
    end

    subgraph Cloud["The Cloud Backend"]
        direction TB
        F[FastAPI Backend]
        G[(PostgreSQL DB)]
    end

    A -->|1. Electrical Signal| B
    B -->|2. CAN Frame 0x1A2| C
    C -->|3. VSS: Vehicle.Speed = 65| D
    D -->|4. Async gRPC Event| E
    E -->|5. HTTP POST| F
    F -->|6. SQL INSERT| G
```

## Step-by-Step Data Flow Explanation

1. **Physical Action:** The driver physically presses the gas pedal in the car.
2. **Hardware Layer (CAN Bus):** The physical sensor detects the pedal press and generates a raw electrical CAN Frame (e.g., ID 0x1A2).
3. **Translation (FeederCAN):** The FeederCAN container intercepts the raw CAN frame, reads its DBC translation file, and converts the raw hexadecimal data into a standardized VSS (Vehicle Signal Specification) format, specifically updating `Vehicle.Speed` to `65`.
4. **State Management (Kuksa):** Kuksa Databroker receives the update from FeederCAN, updates its internal memory, and instantly fires an asynchronous gRPC event to any apps subscribed to speed data.
5. **Application Layer (Velocitas):** Our custom Velocitas Telemetry App receives the gRPC event, formats the speed into a JSON payload, and executes an HTTP POST request over the Ngrok internet tunnel to our Cloud.
6. **Cloud Layer (FastAPI & DB):** The FastAPI backend verifies the car's security token and permanently saves the speed data into the PostgreSQL database.
