//! Command line: the same server options as the OpenSOVD gateway (listen address, authentication, CORS, ...).

use clap::Parser;
use libcli::ServerArgs;

pub const ABOUT: &str = "SDV vehicle SOVD server (OpenSOVD with real APM vehicle data)";

const VERSION_STRING: &str = concat!(env!("VERSION"), " (", env!("COMMIT_SHA"), " ", env!("BUILD_DATE"), ")");

#[derive(Parser)]
#[command(name = "sdv-sovd")]
#[command(version = VERSION_STRING)]
#[command(about = ABOUT)]
#[command(after_help = "\
Reads the vehicle's local MQTT broker (LOCAL_MQTT_HOST, LOCAL_MQTT_PORT, VEHICLE_ID) and never writes vehicle data.
Example:
  sdv-sovd --url http://127.0.0.1:7690/sovd
")]
pub struct Cli {
    #[command(flatten)]
    pub server: ServerArgs,
}
