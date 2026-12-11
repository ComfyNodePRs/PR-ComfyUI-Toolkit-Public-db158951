import base64
from io import BytesIO
from time import monotonic, sleep

from comfy.model_management import throw_exception_if_processing_interrupted
from comfy.utils import ProgressBar
from comfy_api.latest import InputImpl

from .api_client import GrsaiAPI, GrsaiAPIError
from .utils import tensor_to_pil


RESOLUTIONS = {
    "wan-3.0": ("480p", "720p", "1080p"),
    "happywan": ("480p", "720p", "1080p"),
    "minimax-h3": ("480p", "768p", "1080p"),
    "agnes-video-2.5": ("720p", "1080p", "2k"),
}
DURATIONS = {"wan-3.0": (2, 30), "happywan": (2, 45), "minimax-h3": (1, 15), "agnes-video-2.5": (4, 12)}
RATIOS = ("16:9", "9:16", "21:9", "4:3", "1:1", "3:4")
H3_RATIOS = {"16:9": "landscape", "9:16": "portrait"}
MODES = ("文生视频", "图生视频", "首尾帧")


def encode_frame(image):
    if image.shape[0] != 1:
        raise ValueError("视频节点的每个图片输入只接受一张图。")
    stream = BytesIO()
    tensor_to_pil(image)[0].convert("RGB").save(stream, format="PNG")
    return base64.b64encode(stream.getbuffer()).decode("ascii")


def duration_range(model, resolution):
    if model == "minimax-h3" and resolution == "1080p":
        return (1, 10)
    return DURATIONS[model]


def video_payload(model, mode, prompt, resolution, duration, aspect_ratio, reference, first_frame, last_frame):
    if not prompt.strip():
        raise ValueError("请填写视频提示词。")
    if model not in RESOLUTIONS:
        raise ValueError("请选择支持的 GrsAI 视频模型。")
    sizes = RESOLUTIONS[model]
    if resolution == "auto":
        resolution = sizes[0]
    if resolution not in sizes:
        raise ValueError(f"{model} 分辨率请选择：{', '.join(sizes)}。")
    minimum, maximum = duration_range(model, resolution)
    if not minimum <= duration <= maximum:
        raise ValueError(f"{model} 在 {resolution} 下支持 {minimum}–{maximum} 秒。")

    if model == "minimax-h3":
        if aspect_ratio not in H3_RATIOS:
            raise ValueError("MiniMax H3 只支持 16:9 或 9:16。")
        aspect_ratio = H3_RATIOS[aspect_ratio]
    elif aspect_ratio not in RATIOS:
        raise ValueError("请选择列表中的宽高比。")

    payload = {
        "model": model, "prompt": prompt, "aspectRatio": aspect_ratio,
        "resolution": resolution, "duration": duration, "replyType": "async",
    }
    if mode == "文生视频":
        if any(image is not None for image in (reference, first_frame, last_frame)):
            raise ValueError("文生视频不要连接图片；也可以切换到对应模式。")
    elif mode == "图生视频":
        if reference is None or first_frame is not None or last_frame is not None:
            raise ValueError("图生视频只连接「参考图」。要固定首尾画面，请切换到「首尾帧」。")
        payload["images"] = [encode_frame(reference)]
    elif mode == "首尾帧":
        if reference is not None or first_frame is None or last_frame is None:
            raise ValueError("首尾帧模式需要同时连接首帧和尾帧，并断开参考图。")
        payload["firstFrame"] = encode_frame(first_frame)
        payload["lastFrame"] = encode_frame(last_frame)
    else:
        raise ValueError("请选择视频生成模式。")
    return payload


class GrsaiVideoSession:
    CATEGORY = "GrsAI/视频"
    FUNCTION = "generate"
    RETURN_TYPES = ("VIDEO", "STRING")
    RETURN_NAMES = ("视频", "状态")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "credential": ("GRSAI_SESSION_CREDENTIAL",),
                "prompt": ("STRING", {"multiline": True, "default": ""}),
                "model": (list(RESOLUTIONS), {
                    "default": "wan-3.0",
                    "grsai_video_options": {
                        model: {
                            "resolution": ("auto", *sizes),
                            "aspect_ratio": tuple(H3_RATIOS) if model == "minimax-h3" else RATIOS,
                            "duration": {size: duration_range(model, sizes[0] if size == "auto" else size) for size in ("auto", *sizes)},
                        }
                        for model, sizes in RESOLUTIONS.items()
                    },
                }),
                "mode": (MODES, {"default": "文生视频"}),
                "resolution": (("auto", "480p", "720p", "768p", "1080p", "2k"), {
                    "default": "auto", "tooltip": "自动选择当前模型的最低分辨率。"
                }),
                "duration": ("INT", {
                    "default": 4, "min": 1, "max": 45,
                    "tooltip": "Wan 2–30 秒；HappyWan 2–45 秒；H3 1–15 秒（1080p 最多 10 秒）；Agnes 4–12 秒。",
                }),
                "aspect_ratio": (RATIOS, {"default": "16:9"}),
            },
            "optional": {
                "reference": ("IMAGE", {"label": "参考图", "tooltip": "图生视频的参考图，不保证固定为首帧。"}),
                "first_frame": ("IMAGE", {"label": "首帧"}),
                "last_frame": ("IMAGE", {"label": "尾帧"}),
            },
        }

    def generate(self, credential, prompt, model, mode, resolution, duration, aspect_ratio,
                 reference=None, first_frame=None, last_frame=None):
        payload = video_payload(model, mode, prompt, resolution, duration, aspect_ratio,
                                reference, first_frame, last_frame)
        try:
            key = credential()
        except ValueError:
            raise ValueError("GrsAI 密钥已过期，请重新排队。") from None
        if not key:
            raise ValueError("请在蓝色 GrsAI API 节点填写密钥。")

        task_id = None
        api = GrsaiAPI(key)
        with api.session:
            try:
                throw_exception_if_processing_interrupted()
                result = api.submit_video(payload)
                if not isinstance(result, dict):
                    raise GrsaiAPIError("GrsAI 返回的视频任务格式无效。")
                task_id = result.get("id")
                deadline = monotonic() + 2 * 60 * 60
                progress = ProgressBar(100)
                while result.get("status") == "running":
                    if not isinstance(task_id, str) or not task_id:
                        raise GrsaiAPIError("GrsAI 没有返回视频任务 ID。")
                    if monotonic() >= deadline:
                        raise GrsaiAPIError("等待视频超时，请在 GrsAI 日志查询。")
                    percent = result.get("progress")
                    if isinstance(percent, int) and 0 <= percent < 100:
                        progress.update_absolute(percent)
                    for _ in range(5):
                        throw_exception_if_processing_interrupted()
                        sleep(1)
                    throw_exception_if_processing_interrupted()
                    result = api.video_result(task_id)
                    if not isinstance(result, dict):
                        raise GrsaiAPIError("GrsAI 返回的视频任务状态格式无效。")
                if result.get("status") != "succeeded":
                    raise GrsaiAPIError(result.get("error") or f"视频任务未完成：{result.get('status') or '未知'}")
                videos = result.get("results") or []
                if not isinstance(videos, list) or not videos or not isinstance(videos[0], dict) or not isinstance(videos[0].get("url"), str):
                    raise GrsaiAPIError("GrsAI 没有返回视频下载地址。")
                video = InputImpl.VideoFromFile(api.download_video(videos[0]["url"]))
                progress.update_absolute(100)
            except GrsaiAPIError as error:
                suffix = f"（任务 ID：{task_id}）" if task_id else ""
                raise RuntimeError((str(error) + suffix).replace(key, "[已隐藏]")) from None

        status = f"{model} · {mode} · {payload['resolution']} · {duration} 秒 · 任务 {task_id or '已完成'}"
        return (video, status)