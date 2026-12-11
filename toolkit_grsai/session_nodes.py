from .gpt_image_nodes import GrsaiGPTImage_Node
from .nano_banana_2_nodes import GrsaiNanoBanana2_Node
from .nano_banana_pro_nodes import GrsaiNanoBananaPro_Node


class _SessionCredential:
    @classmethod
    def INPUT_TYPES(cls):
        spec = super().INPUT_TYPES()
        del spec["required"]["apikey"]
        spec["required"]["credential"] = ("GRSAI_SESSION_CREDENTIAL",)
        return spec

    def execute(self, credential, **kwargs):
        try:
            key = credential()
        except ValueError:
            return self._create_error_result("API 密钥已过期，请重新排队。")
        if not key:
            return self._create_error_result("请在 GrsAI API 密钥节点填写密钥。")
        return super().execute(apikey=key, **kwargs)


class GrsaiGPTImageSession(_SessionCredential, GrsaiGPTImage_Node):
    pass


class GrsaiNanoBanana2Session(_SessionCredential, GrsaiNanoBanana2_Node):
    pass


class GrsaiNanoBananaProSession(_SessionCredential, GrsaiNanoBananaPro_Node):
    pass
