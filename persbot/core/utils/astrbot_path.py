"""AstrBot path API aliases for legacy plugins."""

from .persbot_path import (
    get_persbot_backups_path,
    get_persbot_config_path,
    get_persbot_data_path,
    get_persbot_knowledge_base_path,
    get_persbot_path,
    get_persbot_plugin_data_path,
    get_persbot_plugin_path,
    get_persbot_root,
    get_persbot_site_packages_path,
    get_persbot_skills_path,
    get_persbot_t2i_templates_path,
    get_persbot_temp_path,
    get_persbot_webchat_path,
)

get_astrbot_backups_path = get_persbot_backups_path
get_astrbot_config_path = get_persbot_config_path
get_astrbot_data_path = get_persbot_data_path
get_astrbot_knowledge_base_path = get_persbot_knowledge_base_path
get_astrbot_path = get_persbot_path
get_astrbot_plugin_data_path = get_persbot_plugin_data_path
get_astrbot_plugin_path = get_persbot_plugin_path
get_astrbot_root = get_persbot_root
get_astrbot_site_packages_path = get_persbot_site_packages_path
get_astrbot_skills_path = get_persbot_skills_path
get_astrbot_t2i_templates_path = get_persbot_t2i_templates_path
get_astrbot_temp_path = get_persbot_temp_path
get_astrbot_webchat_path = get_persbot_webchat_path

__all__ = [name for name in globals() if name.startswith("get_astrbot_")]
