from PIL import Image

from comfy.model_management import throw_exception_if_processing_interrupted

from .api_client import GrsaiAPI, GrsaiAPIError
from .config import GrsaiConfig
from .utils import pil_to_tensor, tensor_to_base64


MODEL = "nano-banana-3"
SIZES = ("1K", "2K", "4K")
RATIOS = tuple(GrsaiConfig.SUPPORTED_NANO_BANANA_AR)


class GrsaiNanoBanana3Session:
    CATEGORY = "GrsAI/图片"
    FUNCTION = "generate"
    RETURN_TYPES = ("IMAGE", "STRING")
    RETURN_NAMES = ("图片", "状态")
    OUTPUT_IS_LIST = (True, False)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "credential": ("GRSAI_SESSION_CREDENTIAL",),
                "prompt": ("STRING", {
                    "multiline": True, "default": "",
                    "tooltip": "要透明背景或拆分图层，请在提示词里明确描述。返回的每张图分别输出。",
                }),
                "aspect_ratio": (RATIOS, {"default": "auto"}),
                "image_size": (SIZES, {"default": "1K"}),
            },
            "optional": {"reference": ("IMAGE", {"label": "参考图"})},
        }

    def generate(self, credential, prompt, aspect_ratio, image_size, reference=None):
        if not prompt.strip():
            raise ValueError("请填写 Nano Banana 3 提示词。")
        if image_size not in SIZES or aspect_ratio not in RATIOS:
            raise ValueError("请选择列表中的宽高比与分辨率（1K、2K、4K）。")
        if reference is not None and reference.shape[0] != 1:
            raise ValueError("Nano Banana 3 的这个参考图输入只接受一张图。")

        throw_exception_if_processing_interrupted()
        try:
            key = credential()
        except ValueError:
            raise ValueError("GrsAI 密钥已过期，请重新排队。") from None
        if not key:
            raise ValueError("请在蓝色 GrsAI API 节点填写密钥。")

        payload = {
            "model": MODEL, "prompt": prompt, "aspectRatio": aspect_ratio,
            "imageSize": image_size, "replyType": "json", "images": [],
        }
        if reference is not None:
            payload["images"] = [tensor_to_base64(reference)]

        api = GrsaiAPI(key)
        try:
            with api.session:
                result = api.generate_banana3(payload)
        except GrsaiAPIError as error:
            detail = str(error).replace(key, "[已隐藏]")
            raise RuntimeError(f"{detail}。若提交结果未知，重跑前先查看 GrsAI 日志。") from None

        if not isinstance(result, dict):
            raise RuntimeError("GrsAI 返回的图片任务格式无效。")
        task_id = str(result.get("id") or "未知").replace(key, "[已隐藏]")
        if result.get("status") != "succeeded":
            detail = str(result.get("error") or result.get("status") or "未知").replace(key, "[已隐藏]")
            raise RuntimeError(f"Nano Banana 3 生成失败：{detail}（任务 ID：{task_id}）")
        results = result.get("results")
        if not isinstance(results, list) or not results:
            raise RuntimeError(f"GrsAI 没有返回图片结果（任务 ID：{task_id}）。")

        images = []
        failed = 0
        for item in results:
            throw_exception_if_processing_interrupted()
            url = item.get("url") if isinstance(item, dict) else None
            if not isinstance(url, str):
                failed += 1
                continue
            try:
                with api.download_banana3_image(url) as stream, Image.open(stream) as image:
                    if "transparency" in image.info:
                        images.append(pil_to_tensor(image.convert("RGBA")))
                    else:
                        images.append(pil_to_tensor(image))
            except (GrsaiAPIError, OSError, Image.DecompressionBombError):
                failed += 1

        if not images:
            raise RuntimeError(f"图片已生成，但下载失败；请在 GrsAI 日志查看（任务 ID：{task_id}）。")
        status = f"{MODEL} · {image_size} · 已获取 {len(images)}/{len(results)} 张 · 任务 {task_id}"
        if failed:
            status += f" · {failed} 张下载失败，请在 GrsAI 日志取回"
        return (images, status)
