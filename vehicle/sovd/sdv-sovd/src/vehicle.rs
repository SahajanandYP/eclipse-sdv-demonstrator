//! The vehicle's real data as SOVD components. READ ONLY: this module only subscribes to and asks questions of the
//! vehicle's local MQTT broker (the same data the fleet hub receives); it never changes anything on the vehicle.
//!
//! Sources (all on the local broker, topic prefix `sdv/fleet/<vehicle id>/`):
//!   summary, live, local/can, ota/state   published by the vehicle gateway and CAN feeder
//!   diag/req -> diag/res/<id>             request and answer with the diagnostics agent (faults, components, system)

use std::collections::{BTreeMap, HashMap};
use std::sync::Arc;
use std::time::{Duration, Instant};

use async_trait::async_trait;
use opensovd_core::{Component, DataError};
use opensovd_models::data::DataCategory;
use opensovd_providers::data::{DataProviderBuilder, ReadableDataResource, Value};
use opensovd_server::Topology;
use rumqttc::{AsyncClient, Event, EventLoop, MqttOptions, Packet, QoS};
use schemars::JsonSchema;
use serde::Serialize;
use serde_json::Value as Json;
use tokio::sync::{Mutex, RwLock, oneshot};

const TARGET: &str = "sdv-sovd";
const DIAG_MAX_AGE: Duration = Duration::from_secs(3);
const DIAG_TIMEOUT: Duration = Duration::from_secs(3);

#[derive(Default, Clone)]
struct State {
    summary: Json,
    live: serde_json::Map<String, Json>,
    can: Json,
    ota: Json,
}

#[derive(Default, Clone)]
struct DiagCache {
    at: Option<Instant>,
    faults: Option<Json>,
    components: Option<Json>,
    system: Option<Json>,
}

/// A consistent copy of everything the data resources read.
#[derive(Clone)]
struct Snapshot {
    vid: String,
    state: State,
    diag: DiagCache,
}

struct Shared {
    client: AsyncClient,
    vid: RwLock<String>,
    state: RwLock<State>,
    pending: Mutex<HashMap<String, oneshot::Sender<Json>>>,
    diag: Mutex<DiagCache>,
    counter: Mutex<u64>,
}

impl Shared {
    async fn on_message(&self, topic: &str, payload: &[u8]) {
        let parts: Vec<&str> = topic.split('/').collect();
        if parts.len() < 4 || parts[0] != "sdv" || parts[1] != "fleet" {
            return;
        }
        let Ok(json) = serde_json::from_slice::<Json>(payload) else { return };
        {
            let mut vid = self.vid.write().await;
            if vid.is_empty() || vid.as_str() == "unknown" {
                *vid = parts[2].to_owned();
            }
        }
        match (parts[3], parts.get(4).copied()) {
            ("summary", None) => self.state.write().await.summary = json,
            ("live", None) => {
                if let Some(signals) = json.get("s").and_then(Json::as_object) {
                    let mut s = self.state.write().await;
                    for (k, v) in signals {
                        s.live.insert(k.clone(), v.clone());
                    }
                }
            }
            ("local", Some("can")) => self.state.write().await.can = json,
            ("ota", Some("state")) => self.state.write().await.ota = json,
            ("diag", Some("res")) => {
                let id = parts.get(5).copied().unwrap_or_default();
                if let Some(tx) = self.pending.lock().await.remove(id) {
                    let data = if json.get("ok").and_then(Json::as_bool) == Some(true) {
                        json.get("data").cloned().unwrap_or(Json::Null)
                    } else {
                        Json::Null
                    };
                    let _ = tx.send(data);
                }
            }
            _ => {}
        }
    }

    /// Asks the diagnostics agent on the vehicle. None if it does not answer in time.
    async fn request(&self, resource: &str) -> Option<Json> {
        let id = {
            let mut c = self.counter.lock().await;
            *c += 1;
            format!("sovd{:x}{:x}", std::process::id(), *c)
        };
        let (tx, rx) = oneshot::channel();
        self.pending.lock().await.insert(id.clone(), tx);
        let vid = self.vid.read().await.clone();
        let body = serde_json::json!({"id": id, "resource": resource, "args": {}}).to_string();
        if self.client.publish(format!("sdv/fleet/{vid}/diag/req"), QoS::AtMostOnce, false, body).await.is_err() {
            self.pending.lock().await.remove(&id);
            return None;
        }
        match tokio::time::timeout(DIAG_TIMEOUT, rx).await {
            Ok(Ok(Json::Null)) | Ok(Err(_)) | Err(_) => {
                self.pending.lock().await.remove(&id);
                None
            }
            Ok(Ok(data)) => Some(data),
        }
    }

    async fn snapshot(&self, diag: bool) -> Snapshot {
        if diag {
            let mut cache = self.diag.lock().await;
            if cache.at.is_none_or(|t| t.elapsed() > DIAG_MAX_AGE) {
                let (faults, components, system) =
                    tokio::join!(self.request("faults"), self.request("components"), self.request("system"));
                *cache = DiagCache { at: Some(Instant::now()), faults, components, system };
            }
        }
        Snapshot { vid: self.vid.read().await.clone(), state: self.state.read().await.clone(), diag: self.diag.lock().await.clone() }
    }
}

// ---------- helpers on JSON ----------
fn num(j: &Json, key: &str) -> Option<f64> {
    j.get(key).and_then(Json::as_f64)
}
fn text(j: &Json, key: &str) -> Option<String> {
    j.get(key).and_then(Json::as_str).map(str::to_owned)
}
fn string_map(j: Option<&Json>) -> Option<BTreeMap<String, String>> {
    Some(j?.as_object()?.iter().filter_map(|(k, v)| Some((k.clone(), v.as_str()?.to_owned()))).collect())
}

#[derive(Serialize, JsonSchema)]
struct Fault {
    code: String,
    severity: String,
    text: String,
}

/// One readable value, computed from a snapshot. `diag` says whether the diagnostics agent must be asked first.
struct Field<T> {
    shared: Arc<Shared>,
    diag: bool,
    get: fn(&Snapshot) -> Result<T, DataError>,
}

#[async_trait]
impl<T> ReadableDataResource for Field<T>
where
    T: Serialize + JsonSchema + Send + Sync + 'static,
{
    type Value = Value<T>;

    async fn read(&self) -> Result<Self::Value, DataError> {
        let snap = self.shared.snapshot(self.diag).await;
        (self.get)(&snap).map(Value::new)
    }
}

fn unavailable() -> DataError {
    DataError::Internal("the vehicle's diagnostics did not answer".to_owned())
}

fn gear_name(g: f64) -> String {
    if g < 0.0 { "reverse" } else if g == 0.0 { "neutral" } else { "forward" }.to_owned()
}

macro_rules! field {
    ($shared:expr, $diag:expr, $f:expr) => {
        Field { shared: Arc::clone($shared), diag: $diag, get: $f }
    };
}

/// Connects to the local broker and builds the two components.
pub async fn topology() -> Topology {
    let host = std::env::var("LOCAL_MQTT_HOST").unwrap_or_else(|_| "127.0.0.1".to_owned());
    let port: u16 = std::env::var("LOCAL_MQTT_PORT").ok().and_then(|p| p.parse().ok()).unwrap_or(1883);
    let vid = std::env::var("VEHICLE_ID").ok().filter(|v| !v.is_empty() && v != "UNPROVISIONED").unwrap_or_else(|| "unknown".to_owned());

    let mut options = MqttOptions::new(format!("sdv-sovd-{}", std::process::id()), host, port);
    options.set_keep_alive(Duration::from_secs(30));
    let (client, eventloop) = AsyncClient::new(options, 64);
    let shared = Arc::new(Shared {
        client,
        vid: RwLock::new(vid),
        state: RwLock::default(),
        pending: Mutex::default(),
        diag: Mutex::default(),
        counter: Mutex::default(),
    });
    tokio::spawn(run_mqtt(Arc::clone(&shared), eventloop));

    let s = &shared;
    let vehicle = DataProviderBuilder::new()
        .read_data("vehicle.id", "Vehicle identification", &DataCategory::IdentData,
            field!(s, false, |x| Ok(x.vid.clone())))
        .read_data("vehicle.speed", "Vehicle speed (km/h)", &DataCategory::CurrentData,
            field!(s, false, |x| Ok(num(&x.state.summary, "speed"))))
        .read_data("vehicle.battery", "Battery state of charge (%)", &DataCategory::CurrentData,
            field!(s, false, |x| Ok(num(&x.state.summary, "soc"))))
        .read_data("vehicle.gear", "Gear (neutral, forward, reverse)", &DataCategory::CurrentData,
            field!(s, false, |x| Ok(num(&x.state.summary, "gear").map(gear_name))))
        .read_data("vehicle.steering_angle", "Steering wheel angle (degrees)", &DataCategory::CurrentData,
            field!(s, false, |x| Ok(num(&x.state.summary, "steer"))))
        .read_data("vehicle.brake_applied", "Brake applied", &DataCategory::CurrentData,
            field!(s, false, |x| Ok(x.state.live.get("Vehicle.Chassis.Brake.PedalPosition").and_then(Json::as_f64).map(|v| v >= 50.0))))
        .read_data("vehicle.parking_brake", "Parking brake engaged", &DataCategory::CurrentData,
            field!(s, false, |x| Ok(x.state.summary.get("park_brake").and_then(Json::as_bool))))
        .read_data("vehicle.data_source", "Vehicle data source (pcan = real vehicle, sim = simulator)", &DataCategory::CurrentData,
            field!(s, false, |x| Ok(text(&x.state.summary, "can_source"))))
        .read_data("faults.active", "Active faults", &DataCategory::CurrentData,
            field!(s, true, |x| {
                let list = x.diag.faults.as_ref().and_then(|f| f.get("active")).and_then(Json::as_array).ok_or_else(unavailable)?;
                Ok(list.iter().map(|f| Fault {
                    code: text(f, "code").unwrap_or_default(),
                    severity: text(f, "severity").unwrap_or_default(),
                    text: text(f, "text").unwrap_or_default(),
                }).collect::<Vec<_>>())
            }))
        .build();
    let computer = DataProviderBuilder::new()
        .read_data("os.version", "Platform version", &DataCategory::IdentData,
            field!(s, true, |x| x.diag.components.as_ref().and_then(|c| text(c, "os_version")).ok_or_else(unavailable)))
        .read_data("apps.versions", "Installed application versions", &DataCategory::IdentData,
            field!(s, true, |x| string_map(x.diag.components.as_ref().and_then(|c| c.get("apps"))).ok_or_else(unavailable)))
        .read_data("containers.state", "Container states", &DataCategory::SysInfo,
            field!(s, true, |x| string_map(x.diag.components.as_ref().and_then(|c| c.get("containers"))).ok_or_else(unavailable)))
        .read_data("services.state", "Service states", &DataCategory::SysInfo,
            field!(s, true, |x| string_map(x.diag.components.as_ref().and_then(|c| c.get("services"))).ok_or_else(unavailable)))
        .read_data("system.uptime_s", "Uptime (seconds)", &DataCategory::SysInfo,
            field!(s, true, |x| Ok(x.diag.system.as_ref().and_then(|c| num(c, "uptime_s")))))
        .read_data("system.storage_free_percent", "Storage free (%)", &DataCategory::SysInfo,
            field!(s, true, |x| Ok(x.diag.system.as_ref().and_then(|c| {
                let (free, total) = (num(c, "data_free_mb")?, num(c, "data_total_mb")?);
                (total > 0.0).then(|| (100.0 * free / total).round())
            }))))
        .read_data("updates.state", "Software update state", &DataCategory::CurrentData,
            field!(s, false, |x| Ok(text(&x.state.ota, "state"))))
        .read_data("updates.blocked_reason", "What a pending update is waiting for", &DataCategory::CurrentData,
            field!(s, false, |x| Ok(text(&x.state.ota, "blocked_reason"))))
        .build();

    let topology = Topology::new();
    match (vehicle, computer) {
        (Ok(vehicle), Ok(computer)) => {
            let mut t = topology.write().await;
            t.add_component(Component::new("apm-dbw", "APM drive-by-wire skateboard").with_data_provider(vehicle));
            t.add_component(Component::new("vehicle-computer", "Vehicle computer (Eclipse Leda)").with_data_provider(computer));
        }
        (a, b) => {
            tracing::error!(target: TARGET, "could not build the data providers: {:?} {:?}", a.err(), b.err());
        }
    }
    topology
}

async fn run_mqtt(shared: Arc<Shared>, mut eventloop: EventLoop) {
    let filter = {
        let vid = shared.vid.read().await.clone();
        if vid == "unknown" { "+".to_owned() } else { vid }
    };
    loop {
        match eventloop.poll().await {
            Ok(Event::Incoming(Packet::ConnAck(_))) => {
                tracing::info!(target: TARGET, "connected to the local broker");
                for kind in ["summary", "live", "local/can", "ota/state", "diag/res/#"] {
                    if let Err(e) = shared.client.subscribe(format!("sdv/fleet/{filter}/{kind}"), QoS::AtLeastOnce).await {
                        tracing::warn!(target: TARGET, "subscribe {kind} failed: {e}");
                    }
                }
            }
            Ok(Event::Incoming(Packet::Publish(p))) => shared.on_message(&p.topic, &p.payload).await,
            Ok(_) => {}
            Err(e) => {
                tracing::warn!(target: TARGET, "local broker not reachable ({e}); retrying");
                tokio::time::sleep(Duration::from_secs(2)).await;
            }
        }
    }
}
