"""
ComfyUI-Grsai 节点注册入口
"""

from .gpt_image_nodes import (
    NODE_CLASS_MAPPINGS as GPT_IMAGE_NODE_CLASS_MAPPINGS,
    NODE_DISPLAY_NAME_MAPPINGS as GPT_IMAGE_NODE_DISPLAY_NAME_MAPPINGS,
)

from .nano_banana_nodes import (
    NODE_CLASS_MAPPINGS as BANANA_NODE_CLASS_MAPPINGS,
    NODE_DISPLAY_NAME_MAPPINGS as BANANA_NODE_DISPLAY_NAME_MAPPINGS,
)

from .nano_banana_pro_nodes import (
    NODE_CLASS_MAPPINGS as BANANA_PRO_NODE_CLASS_MAPPINGS,
    NODE_DISPLAY_NAME_MAPPINGS as BANANA_PRO_NODE_DISPLAY_NAME_MAPPINGS,
)

from .nano_banana_2_nodes import (
    NODE_CLASS_MAPPINGS as BANANA_2_NODE_CLASS_MAPPINGS,
    NODE_DISPLAY_NAME_MAPPINGS as BANANA_2_NODE_DISPLAY_NAME_MAPPINGS,
)

from .session_nodes import GrsaiGPTImageSession, GrsaiNanoBanana2Session, GrsaiNanoBananaProSession
from .video_nodes import GrsaiVideoSession
from .nano_banana_3_nodes import GrsaiNanoBanana3Session

# 合并节点映射，供ComfyUI识别
NODE_CLASS_MAPPINGS = {
    **GPT_IMAGE_NODE_CLASS_MAPPINGS,
    **BANANA_NODE_CLASS_MAPPINGS,
    **BANANA_PRO_NODE_CLASS_MAPPINGS,
    **BANANA_2_NODE_CLASS_MAPPINGS,
    "Grsai_GPTImageSession": GrsaiGPTImageSession,
    "Grsai_VideoSession": GrsaiVideoSession,
    "Grsai_NanoBanana2Session": GrsaiNanoBanana2Session,
    "Grsai_NanoBanana3Session": GrsaiNanoBanana3Session,
    "Grsai_NanoBananaProSession": GrsaiNanoBananaProSession,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    **GPT_IMAGE_NODE_DISPLAY_NAME_MAPPINGS,
    **BANANA_NODE_DISPLAY_NAME_MAPPINGS,
    **BANANA_PRO_NODE_DISPLAY_NAME_MAPPINGS,
    **BANANA_2_NODE_DISPLAY_NAME_MAPPINGS,
    "Grsai_GPTImageSession": "GrsAI GPT Image · 会话凭据",
    "Grsai_VideoSession": "GrsAI 视频生成 · 会话凭据",
    "Grsai_NanoBanana2Session": "GrsAI Nano Banana 2 · 会话凭据",
    "Grsai_NanoBanana3Session": "GrsAI Nano Banana 3 · 会话凭据",
    "Grsai_NanoBananaProSession": "GrsAI Nano Banana Pro · 会话凭据",
}


# 导出节点映射，供ComfyUI识别
__all__ = [
    "NODE_CLASS_MAPPINGS",
    "NODE_DISPLAY_NAME_MAPPINGS",
]

# 版本信息 - 必须与 pyproject.toml 中的版本保持完全一致
__version__ = "1.2.0"

# 插件作者信息
__author__ = "ComfyUI-Grsai Team"
__description__ = "Grsai图像生成节点 - 支持GPT Image，Nano Banana 2, Nano Banana Pro"
