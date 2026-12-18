pub mod adapters;
pub mod commands;
pub mod domain;

use tauri::Manager;

use crate::commands::AppState;

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let builder = tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_process::init());

    #[cfg(desktop)]
    let builder = builder.plugin(tauri_plugin_updater::Builder::new().build());

    builder
        .setup(|app| {
            let config_dir = app
                .path()
                .app_config_dir()
                .expect("failed to resolve app_config_dir");
            let data_dir = app
                .path()
                .app_data_dir()
                .expect("failed to resolve app_data_dir");
            app.manage(AppState::new(config_dir, data_dir));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            commands::get_settings,
            commands::save_settings,
            commands::get_config_status,
            commands::list_whisper_models,
            commands::download_whisper_model,
            commands::delete_whisper_model,
            commands::list_clusters,
            commands::create_cluster,
            commands::update_cluster,
            commands::delete_cluster,
            commands::generate_drill,
            commands::transcribe_pcm,
            commands::generate_oral_feedback,
            commands::generate_written_feedback,
            commands::save_session,
            commands::get_dashboard_summary,
            commands::toggle_mission,
            commands::tokenize_japanese,
        ])
        .run(tauri::generate_context!())
        .expect("error while running Kuchiguse Tauri application");
}
