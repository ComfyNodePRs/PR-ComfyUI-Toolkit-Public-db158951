"""
GrsAI API客户端
封装与grsai.com的所有交互逻辑
"""

from io import BytesIO
import json
from urllib.parse import urlencode, urlsplit

import requests
from typing import Optional, Dict, Any, List, Tuple, TYPE_CHECKING
from concurrent.futures import ThreadPoolExecutor, as_completed

if TYPE_CHECKING:
    from PIL import Image

try:
    from .config import GrsaiConfig, default_config
    from .utils import format_error_message, download_image
except ImportError:
    from config import GrsaiConfig, default_config
    from utils import format_error_message, download_image


class GrsaiAPIError(Exception):
    """API调用异常"""

    pass


GPT_IMAGE_QUALITIES = {
    "gpt-image-2": ("auto",),
    "gpt-image-2-vip": ("auto", "low", "medium", "high"),
    "gpt-image-2.5": ("auto",),
    "gpt-image-2.5-flare": ("auto", "low", "medium", "high"),
    "gpt-image-2.5-sunburst": ("auto", "low", "medium", "high", "xhigh", "max"),
    "gpt-image-2.6": ("auto",),
    "gpt-image-2.6-flare": ("auto", "low", "medium", "high"),
    "gpt-image-2.6-sunburst": ("auto", "low", "medium", "high"),
}
GPT_IMAGE_HD_MODELS = frozenset({
    "gpt-image-2-vip", "gpt-image-2.5-flare", "gpt-image-2.5-sunburst",
    "gpt-image-2.6-flare", "gpt-image-2.6-sunburst",
})


GPT_IMAGE_AUTO_BACKGROUND_MODELS = frozenset({"gpt-image-2", "gpt-image-2.5"})


class GrsaiAPI:
    """GrsAI API客户端类"""

    def __init__(self, api_key: str, config: Optional[GrsaiConfig] = None):
        """
        初始化API客户端

        Args:
            api_key: API密钥
            config: 配置对象
        """
        if not api_key or not api_key.strip():
            raise GrsaiAPIError("API密钥在初始化时不能为空")

        self.api_key = api_key
        self.config = config or default_config
        self.session = requests.Session()
        self._setup_session()

    def _setup_session(self):
        """设置HTTP会话"""
        self.session.headers.update(
            {
                "Content-Type": "application/json; charset=utf-8",
                "User-Agent": "ComfyUI-GrsAI/1.0",
            }
        )

        # 直接使用传入的API密钥设置认证头
        self.session.headers["Authorization"] = f"Bearer {self.api_key}"

    def _make_request(
        self,
        method: str,
        endpoint: str,
        data: Optional[Dict] = None,
        timeout: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        发送HTTP请求

        Args:
            method: HTTP方法
            endpoint: API端点
            data: 请求数据
            timeout: 超时时间

        Returns:
            Dict: API响应数据

        Raises:
            GrsaiAPIError: API调用失败
        """
        url = f"{self.config.get_config('api_base_url')}{endpoint}"
        timeout = 700 if timeout is None else timeout
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        try:
            if method.upper() == "POST":
                response = self.session.post(
                    url, json=data, timeout=timeout, headers=headers
                )
            else:
                response = self.session.get(url, timeout=timeout, headers=headers)

            # 检查HTTP状态码
            if response.status_code == 200:
                json_data = ""
                if response.text.startswith("data: "):
                    json_data = response.text[6:]
                else:
                    json_data = response.text
                # 打印response结果，字符串
                result = json.loads(json_data)
                return result
            elif response.status_code == 401:
                raise GrsaiAPIError("API密钥无效或已过期")
            elif response.status_code == 429:
                raise GrsaiAPIError("请求频率过高")
            elif response.status_code >= 500:
                raise GrsaiAPIError(f"服务器错误: {response.status_code}")
            else:
                error_msg = f"API请求失败: {response.status_code}"
                try:
                    error_data = response.json()
                    if "error" in error_data:
                        error_msg += f" - {error_data['error']}"
                except:
                    pass
                raise GrsaiAPIError(error_msg)

        except requests.exceptions.Timeout:
            raise GrsaiAPIError("请求超时，请检查网络连接")
        except requests.exceptions.ConnectionError:
            raise GrsaiAPIError("网络连接失败，请检查网络设置")
        except GrsaiAPIError:
            raise
        except Exception as e:
            raise GrsaiAPIError(format_error_message(e, "网络请求"))

    def generate_banana3(self, payload: dict) -> dict:
        return self._make_request("POST", "/v1/api/generate", data=payload)

    def submit_video(self, payload: dict) -> dict:
        try:
            return self._make_request("POST", "/v1/api/generate", data=payload, timeout=60)
        except GrsaiAPIError as error:
            raise GrsaiAPIError(f"{error}。提交结果可能未知，重跑前先查看 GrsAI 日志。") from None

    def video_result(self, task_id: str) -> dict:
        query = urlencode({"id": task_id})
        return self._make_request("GET", f"/v1/api/result?{query}", timeout=20)

    @staticmethod
    def _download_result_media(url: str, label: str, limit_mib: int) -> BytesIO:
        try:
            parts = urlsplit(url)
            host = parts.hostname or ""
            if (parts.scheme != "https" or parts.username is not None or parts.port not in (None, 443)
                    or not (host == "aitohumanize.com" or host.endswith(".aitohumanize.com"))):
                raise GrsaiAPIError(f"{label}结果地址不在 GrsAI 文档所用的媒体域名内。")
        except ValueError:
            raise GrsaiAPIError(f"GrsAI 返回的{label}地址格式无效。") from None

        limit = limit_mib * 1024 * 1024
        media = BytesIO()
        try:
            # The result CDN must never receive the GrsAI API authorization header.
            with requests.get(url, stream=True, timeout=(10, 60), allow_redirects=False) as response:
                if response.status_code != 200:
                    raise GrsaiAPIError(f"{label}下载失败（HTTP {response.status_code}）。")
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if media.tell() + len(chunk) > limit:
                        raise GrsaiAPIError(f"返回的{label}超过 {limit_mib} MiB 下载上限。")
                    media.write(chunk)
        except requests.RequestException:
            raise GrsaiAPIError(f"{label}下载失败，请检查网络并在 GrsAI 日志取回已有结果。") from None
        if not media.tell():
            raise GrsaiAPIError(f"GrsAI 返回了空{label}。")
        media.seek(0)
        return media

    def download_video(self, url: str) -> BytesIO:
        return self._download_result_media(url, "视频", 256)

    def download_banana3_image(self, url: str) -> BytesIO:
        return self._download_result_media(url, "图片", 64)

    def gpt_image_generate_image(
        self,
        prompt: str,
        model: str = "gpt-image-2",
        aspect_ratio: Optional[str] = None,
        urls: List[str] = [],
        quality: str = "auto",
        background: str = "auto",
    ) -> Tuple[List["Image.Image"], List[str], List[str]]:
        supported_qualities = GPT_IMAGE_QUALITIES.get(model)
        if supported_qualities is None:
            raise GrsaiAPIError(f"不支持的 GPT Image 模型: {model}")
        if quality not in supported_qualities:
            raise GrsaiAPIError(f"{model} 的 quality 请选择: {', '.join(supported_qualities)}")
        if background not in ("auto", "transparent"):
            raise GrsaiAPIError("background 请选择 auto 或 transparent")
        if background == "transparent" and model in GPT_IMAGE_AUTO_BACKGROUND_MODELS:
            raise GrsaiAPIError(f"{model} 的背景请选择 auto；透明背景可使用 2.5 Flare / Sunburst。")
        if model in GPT_IMAGE_HD_MODELS and aspect_ratio and ":" in aspect_ratio:
            raise GrsaiAPIError(f"{model} 请选择像素尺寸，例如 2048x2048，而不是比例")
        payload = {
            "model": model,
            "prompt": prompt,
            "images": urls,
            "aspectRatio": aspect_ratio or "auto",
            "quality": quality,
            "replyType": "json",
        }
        if background == "transparent":
            payload["background"] = background

        print("🎨 开始生成图像...")
        # 发送请求
        try:
            response = self._make_request("POST", "/v1/api/generate", data=payload)
        except Exception as e:
            # 确保将所有底层异常统一包装成我们的自定义异常
            if isinstance(e, GrsaiAPIError):
                raise e
            raise GrsaiAPIError(format_error_message(e, "图像生成"))

        if not isinstance(response, dict):
            raise GrsaiAPIError(f"API响应格式错误: 期望字典，实际为 {type(response)}")

        status = response.get("status")
        if status is None:
            # 如果没有status字段，可能是直接报错了但http code是200
            if "error" in response:
                raise GrsaiAPIError(f"API返回错误: {response['error']}")
            raise GrsaiAPIError(f"API响应缺失 'status' 字段: {response}")

        if status != "succeeded":
            detail = response.get("error") or status
            raise GrsaiAPIError(f"图像生成失败: {detail} | 任务: {response.get('id', '未知')}")

        print("🎨 图像生成成功, 开始下载图像...")

        results = response.get("results", [])
        if not results:
            raise GrsaiAPIError("API返回成功但没有图像结果")
        resultsUrls = [result["url"] for result in results]
        pil_images = []
        image_urls = []
        errors = []

        def thread_download_image(url):
            try:
                # 下载图像
                print(f"⬇️ 正在下载生成的图像...")
                timeout = self.config.get_config("timeout", 120)
                pil_image = download_image(url, timeout=timeout)
                if pil_image is None:
                    raise GrsaiAPIError(
                        "图像生成成功，但图像下载失败，可能是网络超时或服务异常"
                    )
                print(f"✅ 图像生成并下载成功")
                # 直接返回PIL图像和URL，这是与之前最大的不同
                return pil_image, url
            except Exception as e:
                raise GrsaiAPIError(f"下载或处理图像时出错: {str(e)}")

        with ThreadPoolExecutor(max_workers=len(resultsUrls)) as executor:
            futures = {
                executor.submit(thread_download_image, s): s for s in resultsUrls
            }

            for future in as_completed(futures):
                try:
                    result = future.result()
                    if isinstance(result, Exception):
                        # 简化错误信息，不显示技术细节
                        errors.append(f"图像生成失败")
                    else:
                        pil_img, url = result
                        pil_images.append(pil_img)
                        image_urls.append(url)
                except Exception as exc:
                    errors.append(f"图像生成异常")
        return pil_images, image_urls, errors

    def banana_generate_image(
        self,
        prompt: str,
        model: str = "nano-banana-fast",
        urls: List[str] = [],
        aspect_ratio: Optional[str] = None,
        image_size: Optional[str] = None,
    ) -> Tuple[List["Image.Image"], List[str], List[str]]:
        """
        Nano Banana API 调用

        Args:
            prompt: 编辑或生成描述。
            model: 使用的模型，默认 "nano-banana-fast"。
                   可选值："nano-banana-fast"、"nano-banana"、"nano-banana-pro"、"nano-banana-pro-vt"。
            urls: 可选的参考/输入图片 URL 列表（用于编辑场景）。
            image_size: 仅 nano-banana-pro / nano-banana-pro-vt 支持的输出尺寸，可选 "1K" | "2K" | "4K"。

        Returns:
            (pil_images, image_urls, errors)
        """
        payload = {
            "model": model,
            "prompt": prompt,
            "urls": urls,
            "shutProgress": True,
        }

        if image_size:
            # ComfyUI 侧无法基于模型动态隐藏 imageSize 参数，因此在非支持模型上直接忽略该参数
            if default_config.nano_banana_model_supports_image_size(model):
                if not default_config.validate_nano_banana_image_size(image_size):
                    raise GrsaiAPIError(
                        f"不支持的 imageSize: {image_size}. 支持的选项: {', '.join(default_config.SUPPORTED_NANO_BANANA_SIZES)}"
                    )
                payload["imageSize"] = image_size

        if aspect_ratio:
            if not default_config.validate_nano_banana_aspect_ratio(aspect_ratio):
                raise GrsaiAPIError(
                    f"不支持的宽高比: {aspect_ratio}. 支持的选项: {', '.join(default_config.SUPPORTED_NANO_BANANA_AR)}"
                )
            payload["aspectRatio"] = aspect_ratio

        print("🍌 开始调用 Nano Banana 接口...")
        try:
            response = self._make_request("POST", "/v1/draw/nano-banana", data=payload)
        except Exception as e:
            if isinstance(e, GrsaiAPIError):
                raise e
            raise GrsaiAPIError(format_error_message(e, "Nano Banana 调用"))

        pil_images: List["Image.Image"] = []
        image_urls: List[str] = []
        errors: List[str] = []

        # 兼容两种返回结构：单 url 或 results 列表
        results_urls: List[str] = []
        if isinstance(response, dict):
            if isinstance(response.get("results"), list):
                try:
                    results_urls = [item["url"] for item in response["results"]]
                except Exception:
                    pass
            if not results_urls and isinstance(response.get("url"), str):
                results_urls = [response["url"]]

        if not results_urls:
            raise GrsaiAPIError("Nano Banana API 返回中未找到可用的图片 URL")

        def thread_download_image(image_url: str):
            try:
                print("⬇️ 正在下载生成的图像...")
                timeout = self.config.get_config("timeout", 220)
                pil_image = download_image(image_url, timeout=timeout)
                if pil_image is None:
                    raise GrsaiAPIError("图像下载失败，可能是网络超时或服务异常")
                print("✅ 图像下载成功")
                return pil_image, image_url
            except Exception as e:
                raise GrsaiAPIError(f"下载或处理图像时出错: {str(e)}")

        with ThreadPoolExecutor(max_workers=len(results_urls)) as executor:
            futures = {
                executor.submit(thread_download_image, url): url for url in results_urls
            }
            for future in as_completed(futures):
                try:
                    result = future.result()
                    if isinstance(result, tuple) and len(result) == 2:
                        img, url = result
                        pil_images.append(img)
                        image_urls.append(url)
                    else:
                        errors.append("未知的下载结果格式")
                except Exception:
                    errors.append("图像生成或下载异常")

        return pil_images, image_urls, errors

    def flux_generate_image(
        self,
        prompt: str,
        model: str = "flux-kontext-pro",
        seed: Optional[int] = None,
        aspect_ratio: Optional[str] = None,
        urls: List[str] = [],
        output_format: Optional[str] = None,
        safety_tolerance: Optional[int] = None,
        prompt_upsampling: Optional[bool] = None,
        guidance_scale: Optional[float] = None,
        num_inference_steps: Optional[int] = None,
    ) -> Tuple["Image.Image", str]:
        # 构建请求数据
        payload = {
            "model": model,
            "prompt": prompt,
            "urls": urls,
            "shutProgress": True,
            "cdn": "zh",
        }

        # 动态添加所有非空的可选参数
        # 这种方式更简洁且易于维护
        optional_params = {
            "seed": seed,
            "aspectRatio": aspect_ratio,
            "output_format": output_format,
            "safetyTolerance": safety_tolerance,
            "promptUpsampling": prompt_upsampling,
            "guidance": guidance_scale,
            "steps": num_inference_steps,
        }

        for key, value in optional_params.items():
            # 只有当值不是None，或者对于字符串，不是空字符串时，才添加到payload
            if value is not None and value != "":
                payload[key] = value

        print("🎨 开始生成图像...")
        # 发送请求
        try:
            response = self._make_request("POST", "/v1/draw/flux", data=payload)
        except Exception as e:
            # 确保将所有底层异常统一包装成我们的自定义异常
            if isinstance(e, GrsaiAPIError):
                raise e
            raise GrsaiAPIError(format_error_message(e, "图像生成"))

        status = response["status"]
        if status != "succeeded":
            print(f"🎨 图像生成失败: {response['id']}")
            print(json.dumps(response, indent=4, ensure_ascii=False))
            raise GrsaiAPIError(f"图像生成失败: {response['id']}")

        print("🎨 图像生成成功, 开始下载图像...")

        image_url = response["url"]
        print(image_url)
        if not isinstance(image_url, str) or not image_url.startswith("http"):
            raise GrsaiAPIError(f"API返回了无效的图片URL格式: {str(image_url)[:100]}")

        try:
            # 下载图像
            print("⬇️ 正在下载生成的图像...")
            timeout = self.config.get_config("timeout", 120)  # 提供一个默认值
            pil_image = download_image(image_url, timeout=timeout)
            if pil_image is None:
                # 这里的错误信息可以更具体
                raise GrsaiAPIError("图像下载失败，可能是网络超时或服务异常")

            print("✅ 图像生成并下载成功")
            # 直接返回PIL图像和URL，这是与之前最大的不同
            return pil_image, image_url

        except Exception as e:
            raise GrsaiAPIError(f"下载或处理图像时出错: {str(e)}")

    def test_connection(self) -> bool:
        """
        测试API连接

        Returns:
            bool: 连接是否成功
        """
        try:
            # 尝试一个简单的请求来测试连接
            self.flux_generate_image("test", seed=1)
            return True
        except:
            return False

    def get_api_status(self) -> Dict[str, Any]:
        """
        获取API状态信息

        Returns:
            Dict: 状态信息
        """
        status = {
            "api_key_valid": bool(self.config.get_api_key()),
            "base_url": self.config.get_config("api_base_url"),
            "model": self.config.get_config("model"),
            "timeout": self.config.get_config("timeout"),
        }

        # 测试连接
        try:
            status["connection_ok"] = self.test_connection()
        except:
            status["connection_ok"] = False

        return status
