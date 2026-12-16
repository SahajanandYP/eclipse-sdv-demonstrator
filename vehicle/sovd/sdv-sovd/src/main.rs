//! SDV vehicle SOVD server: the OpenSOVD server with the vehicle's real data (see vehicle.rs).

mod cli;
mod vehicle;

use std::process::ExitCode;

use clap::Parser;
use opensovd_server::Server;
use serde::Serialize;

#[derive(Debug, Clone, Serialize, schemars::JsonSchema)]
struct VendorInfo {
    version: &'static str,
    sha1: &'static str,
    build_date: &'static str,
    name: &'static str,
}

const TARGET: &str = "sdv-sovd";

const VENDOR_INFO: VendorInfo = VendorInfo {
    version: env!("VERSION"),
    sha1: env!("COMMIT_SHA"),
    build_date: env!("BUILD_DATE"),
    name: "SDV vehicle SOVD server (OpenSOVD)",
};

#[tokio::main(flavor = "current_thread")]
async fn main() -> ExitCode {
    let cli = cli::Cli::parse();
    if let Err(e) = libcli::init_tracing("warn,sdv-sovd=info,srv=info", None) {
        eprintln!("Failed to initialize tracing: {e}");
        return ExitCode::FAILURE;
    }
    if let Err(e) = run(cli).await {
        eprintln!("Error: {e:?}");
        return ExitCode::FAILURE;
    }
    ExitCode::SUCCESS
}

async fn run(cli: cli::Cli) -> anyhow::Result<()> {
    tracing::info!(target: TARGET, version = %VENDOR_INFO.version, sha1 = %VENDOR_INFO.sha1, "{}", cli::ABOUT);
    let args = &cli.server;

    let mut builder = Server::builder();
    if let Some(auth) = args.auth()? {
        builder = builder.auth(auth);
    }
    let listener = args.listen().await?;
    builder = builder.listener(listener);
    builder = builder.topology(vehicle::topology().await);

    let cors = args.cors();
    if let Some((path, dir)) = args.serve_dir()? {
        builder = builder.service(path, dir);
    }
    builder = builder.shutdown(async move {
        libcli::shutdown_signal().await;
    });

    let server = builder
        .layer(opensovd_extra::trace::server_layer())
        .layer(tower::util::option_layer(cors))
        .base_uri(args.url().clone())?
        .vendor_info(VENDOR_INFO)
        .build()?;

    libcli::notify_ready();
    server.serve().await?;
    tracing::info!(target: TARGET, "Shutdown complete");
    Ok(())
}
