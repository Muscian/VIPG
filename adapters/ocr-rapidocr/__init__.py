from pathlib import Path
from typing import Any

from PIL import Image


class RapidOCRAdapter:
    def __init__(self, recognition_model: Path | None = None) -> None:
        self.model = recognition_model
        self.engine: Any = None

    def recognize(self, image: Image.Image) -> str:
        import cv2
        import numpy as np
        from rapidocr_onnxruntime import RapidOCR

        if self.engine is None:
            cv2.setNumThreads(1)
            options = (
                {"rec_model_path": str(self.model)}
                if self.model and self.model.is_file()
                else {}
            )
            self.engine = RapidOCR(
                intra_op_num_threads=2, inter_op_num_threads=1, **options
            )
        rgb = np.asarray(image.convert("RGB"))
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        binary = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 21, 7
        )
        for prepared in (binary, cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)):
            rows, _ = self.engine(prepared)
            if rows:
                text = "\n".join(str(row[1]) for row in rows if float(row[2]) >= 0.45)
                if text:
                    return text
        return ""
