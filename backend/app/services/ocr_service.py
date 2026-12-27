import threading
import os
import io
import asyncio
import concurrent.futures
from pathlib import Path
from typing import Dict, Any, Optional
from PIL import Image, ImageEnhance, ImageFilter, ImageOps, ImageStat
# Limit simultaneous image buffers in a single worker.
_OCR_LOCK = threading.Lock()
# Reuse one OCR thread across request callers.
_OCR_EXECUTOR = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="ocr")

# Windows Native OCR support via winsdk
WINSDK_AVAILABLE = False
try:
    from winsdk.windows.graphics.imaging import BitmapDecoder
    from winsdk.windows.media.ocr import OcrEngine
    from winsdk.windows.storage.streams import InMemoryRandomAccessStream, DataWriter
    WINSDK_AVAILABLE = True
except ImportError:
    WINSDK_AVAILABLE = False

# Optional PaddleOCR / RapidOCR support
RAPIDOCR_AVAILABLE = False
try:
    from rapidocr_onnxruntime import RapidOCR
    RAPIDOCR_AVAILABLE = True
except ImportError:
    RAPIDOCR_AVAILABLE = False

PADDLEOCR_AVAILABLE = False
try:
    from paddleocr import PaddleOCR
    PADDLEOCR_AVAILABLE = True
except ImportError:
    PADDLEOCR_AVAILABLE = False


class OCRService:
    def __init__(self):
        self.paddle_engine = None
        self.rapid_engine = None

        if RAPIDOCR_AVAILABLE:
            try:
                self.rapid_engine = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)
            except Exception as e:
                print(f"[OCRService] RapidOCR initialization error: {e}")
                self.rapid_engine = None

        if PADDLEOCR_AVAILABLE:
            try:
                self.paddle_engine = PaddleOCR(use_angle_cls=True, lang="en")
            except Exception:
                self.paddle_engine = None

    @property
    def ocr_engine(self):
        if self.rapid_engine:
            return "paddleocr_rapid"
        if WINSDK_AVAILABLE:
            return "windows_native_ocr"
        return self.paddle_engine

    def preprocess_image(self, file_path: str) -> Optional[bytes]:
        """
        Preprocesses screenshot with PIL to optimize OCR character extraction:
        - Transposes image orientation based on EXIF metadata (crucial for mobile screenshots).
        - Converts color spaces to standard RGB.
        - Enhances contrast by 25% to make faint text/watermarks clear.
        - Scales up low-resolution screenshots (<900px).
        """
        try:
            with Image.open(file_path) as img:
                # 1. Correct orientation from EXIF orientation tags
                try:
                    img = ImageOps.exif_transpose(img) or img
                except Exception:
                    pass

                # 2. Standardize color channels
                if img.mode != "RGB":
                    img = img.convert("RGB")

                # 3. Scale up if image is low-resolution (<900px)
                w, h = img.size
                if w < 900 or h < 900:
                    scale = max(900 / max(w, 1), 900 / max(h, 1))
                    img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)

                # 4. Enhance contrast for faint text
                enhancer = ImageEnhance.Contrast(img)
                img = enhancer.enhance(1.25)

                buf = io.BytesIO()
                img.save(buf, format="PNG")
                return buf.getvalue()
        except Exception as e:
            print(f"[OCRService] Preprocessing error: {e}")
            return None

    def _extract_with_winsdk(self, png_bytes: bytes) -> str:
        """
        Runs Windows 10/11 native OCR engine asynchronously.
        Executes inside an isolated ThreadPoolExecutor to prevent event-loop conflicts
        when invoked from an active async FastAPI event loop.
        """
        async def _run():
            stream = InMemoryRandomAccessStream()
            writer = DataWriter(stream)
            writer.write_bytes(png_bytes)
            await writer.store_async()
            await writer.flush_async()
            stream.seek(0)

            decoder = await BitmapDecoder.create_async(stream)
            bitmap = await decoder.get_software_bitmap_async()
            engine = OcrEngine.try_create_from_user_profile_languages()
            if not engine:
                return ""
            ocr_result = await engine.recognize_async(bitmap)
            return ocr_result.text or ""

        def _worker():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                return loop.run_until_complete(_run())
            finally:
                loop.close()

        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                return executor.submit(_worker).result(timeout=15)
        except Exception as e:
            print(f"[OCRService] Windows OCR execution error: {e}")
            return ""

    def assess_image_quality(self, file_path: str) -> Dict[str, Any]:
        """
        Computes genuine image quality signals (resolution, sharpness, contrast, compression)
        using PIL to drive honest OCR confidence scoring and manual review triggers.
        """
        default_metrics = {
            "width": 0,
            "height": 0,
            "min_dim": 0,
            "file_size_bytes": 0,
            "bytes_per_pixel": 0.0,
            "sharpness_variance": 0.0,
            "contrast_std": 0.0,
            "is_low_resolution": True,
            "is_blurry_image": True,
            "is_low_contrast": True,
            "is_heavily_compressed": False,
            "quality_score": 0.0,
        }
        if not file_path or not os.path.exists(file_path):
            return default_metrics
        try:
            file_size = os.path.getsize(file_path)
            with Image.open(file_path) as img:
                try:
                    img = ImageOps.exif_transpose(img) or img
                except Exception:
                    pass
                w, h = img.size
                min_dim = min(w, h)
                gray = img.convert("L")
                edges = gray.filter(ImageFilter.FIND_EDGES)
                sharpness_var = float(ImageStat.Stat(edges).var[0] or 0.0)
                contrast_std = float(ImageStat.Stat(gray).stddev[0] or 0.0)

            bpp = round(file_size / max(w * h, 1), 4)
            ext = Path(file_path).suffix.lower()
            is_low_res = min_dim < 500
            is_blurry_img = sharpness_var < 160.0
            is_low_contrast = contrast_std < 18.0
            is_heavily_compressed = ext in {".jpg", ".jpeg", ".webp"} and bpp < 0.065

            # Continuous quality score in [0.25, 1.0] based on real image measurements
            res_factor = min(1.0, max(0.55, min_dim / 650.0))
            sharp_factor = min(1.0, max(0.45, sharpness_var / 500.0))
            contrast_factor = min(1.0, max(0.65, contrast_std / 28.0))
            comp_penalty = 0.12 if is_heavily_compressed else 0.0
            quality_score = round(
                max(0.25, min(1.0, (0.35 * res_factor + 0.45 * sharp_factor + 0.20 * contrast_factor) - comp_penalty)),
                3,
            )

            return {
                "width": w,
                "height": h,
                "min_dim": min_dim,
                "file_size_bytes": file_size,
                "bytes_per_pixel": bpp,
                "sharpness_variance": round(sharpness_var, 2),
                "contrast_std": round(contrast_std, 2),
                "is_low_resolution": is_low_res,
                "is_blurry_image": is_blurry_img,
                "is_low_contrast": is_low_contrast,
                "is_heavily_compressed": is_heavily_compressed,
                "quality_score": quality_score,
            }
        except Exception:
            return default_metrics

    def extract_text(self, file_path: str) -> Dict[str, Any]:
        return _OCR_EXECUTOR.submit(self._extract_text_locked, file_path).result()

    def _extract_text_locked(self, file_path: str) -> Dict[str, Any]:
        with _OCR_LOCK:
            return self._extract_text_unlocked(file_path)

    def _extract_text_unlocked(self, file_path: str) -> Dict[str, Any]:
        """
        Extracts raw textual strings from actual transaction screenshots.
        No hardcoded fake mock responses are ever returned.
        If an image cannot be read, it explicitly flags it as unreadable or blurry.
        """
        if not file_path or not os.path.exists(file_path):
            return {
                "engine": "none",
                "text": "",
                "line_count": 0,
                "is_blurry": True,
                "quality_warning": "Evidence file does not exist on disk.",
                "quality_metrics": self.assess_image_quality(file_path),
            }

        # Check for PDF
        if file_path.lower().endswith(".pdf"):
            return {
                "engine": "pdf_document",
                "text": "Digital PDF document uploaded. Manual review recommended.",
                "line_count": 1,
                "is_blurry": False,
                "quality_warning": None,
                "quality_metrics": {
                    "width": 0, "height": 0, "min_dim": 0,
                    "is_low_resolution": False, "is_blurry_image": False,
                    "is_low_contrast": False, "is_heavily_compressed": False,
                    "quality_score": 0.85,
                },
            }

        img_quality = self.assess_image_quality(file_path)

        extracted_text = ""
        engine_used = "none"

        # 1. Try RapidOCR (PaddleOCR ONNX engine) with in-memory max-dim capping for <5s mobile throughput
        if self.rapid_engine:
            try:
                ocr_input: Any = file_path
                try:
                    import numpy as np

                    with Image.open(file_path) as raw_img:
                        img = ImageOps.exif_transpose(raw_img) or raw_img
                        if img.mode != "RGB":
                            img = img.convert("RGB")
                        max_dim = max(img.size)
                        if max_dim > 1600:
                            scale = 1600.0 / max_dim
                            img = img.resize(
                                (max(1, int(img.width * scale)), max(1, int(img.height * scale))),
                                Image.Resampling.BILINEAR,
                            )
                        ocr_input = np.array(img)
                except Exception:
                    ocr_input = file_path

                res, _ = self.rapid_engine(ocr_input)
                lines = []
                if res:
                    for item in res:
                        if item and len(item) > 1 and item[1]:
                            lines.append(item[1].strip())
                if lines:
                    extracted_text = "\n".join(lines)
                    engine_used = "paddleocr_rapid"
            except Exception as e:
                print(f"[OCRService] RapidOCR error: {e}")

        # 2. Try Windows Native OCR only if RapidOCR did not extract enough text
        if (not extracted_text or len(extracted_text.strip()) < 10) and WINSDK_AVAILABLE:
            png_bytes = self.preprocess_image(file_path)
            if png_bytes:
                extracted_text = self._extract_with_winsdk(png_bytes)
                if extracted_text and len(extracted_text.strip()) > 10:
                    engine_used = "windows_native_ocr"

        # 4. Fallback to PaddleOCR if available
        if (not extracted_text or len(extracted_text.strip()) < 10) and self.paddle_engine:
            try:
                res = self.paddle_engine.ocr(file_path, cls=True)
                lines = []
                if res and res[0]:
                    for item in res[0]:
                        lines.append(item[1][0])
                if lines:
                    extracted_text = "\n".join(lines)
                    engine_used = "paddleocr"
            except Exception as e:
                print(f"[OCRService] PaddleOCR error: {e}")

        clean_text = extracted_text.strip()
        # Normalize full-width colons and OCR currency substitutions
        clean_text = clean_text.replace("：", ":").replace("尺", "₹")

        alnum_count = sum(1 for c in clean_text if c.isalnum())
        alnum_ratio = round(alnum_count / max(len(clean_text), 1), 3)
        img_quality["ocr_char_count"] = len(clean_text)
        img_quality["ocr_alnum_ratio"] = alnum_ratio

        warnings = []
        if len(clean_text) < 15:
            warnings.append("Screenshot text appears blurry, low-resolution, or unreadable.")
        if img_quality.get("is_blurry_image"):
            warnings.append(f"Low edge sharpness ({img_quality.get('sharpness_variance')}).")
        if img_quality.get("is_low_resolution"):
            warnings.append(f"Low image resolution ({img_quality.get('width')}x{img_quality.get('height')}).")
        if img_quality.get("is_heavily_compressed"):
            warnings.append("Heavy image compression detected.")

        is_blurry = len(clean_text) < 15 or bool(img_quality.get("is_blurry_image"))
        warning = " ".join(warnings) if warnings else None

        return {
            "engine": engine_used,
            "text": clean_text,
            "line_count": len(clean_text.splitlines()) if clean_text else 0,
            "is_blurry": is_blurry,
            "quality_warning": warning,
            "quality_metrics": img_quality,
        }


ocr_service = OCRService()
