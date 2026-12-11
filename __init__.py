"""Team GrsAI, OpenAI Images and QuickRouter nodes for ComfyUI."""
from . import toolkit_endpoint, toolkit_grsai

NODE_CLASS_MAPPINGS = {
    **toolkit_endpoint.NODE_CLASS_MAPPINGS,
    **toolkit_grsai.NODE_CLASS_MAPPINGS,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    **toolkit_endpoint.NODE_DISPLAY_NAME_MAPPINGS,
    **toolkit_grsai.NODE_DISPLAY_NAME_MAPPINGS,
}
WEB_DIRECTORY = "./web"

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
