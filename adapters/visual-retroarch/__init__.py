from pathlib import Path


def settings(preset: Path) -> str:
    value = str(preset.resolve())
    if '"' in value or "\n" in value:
        raise ValueError("Ruta de shader inválida")
    return (
        f'video_shader_enable = "true"\nvideo_shader = "{value}"\n'
        'ai_service_enable = "true"\nai_service_mode = "1"\nai_service_pause = "false"\n'
        'ai_service_url = "http://127.0.0.1:17865/retroarch"\n'
    )
