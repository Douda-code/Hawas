"""Export the fine-tuned NER model to ONNX format with optional INT8 quantization.

Usage:
    python scripts/export_onnx.py                         # export only
    python scripts/export_onnx.py --quantize              # export + INT8 quantize
    python scripts/export_onnx.py --model-dir path/to/model --out-dir path/to/onnx
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from app.ner.pipeline import MODELS_DIR

MODEL_DIR_DEFAULT = MODELS_DIR
ONNX_DIR_DEFAULT = MODEL_DIR_DEFAULT / "onnx"


def export_onnx(model_dir: Path, out_dir: Path, *, quantize: bool = False) -> None:
    from optimum.onnxruntime import ORTModelForTokenClassification
    from transformers import AutoTokenizer

    print(f"Loading model from {model_dir} ...")
    tokenizer = AutoTokenizer.from_pretrained(str(model_dir))
    model = ORTModelForTokenClassification.from_pretrained(
        str(model_dir), export=True,
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(out_dir))
    tokenizer.save_pretrained(str(out_dir))

    label_list_src = model_dir / "label_list.json"
    if label_list_src.exists():
        shutil.copy2(label_list_src, out_dir / "label_list.json")

    print(f"ONNX model saved to {out_dir}")

    if quantize:
        from optimum.onnxruntime import ORTQuantizer
        from optimum.onnxruntime.configuration import AutoQuantizationConfig

        quantizer = ORTQuantizer.from_pretrained(str(out_dir))
        qconfig = AutoQuantizationConfig.avx512_vnni(is_static=False, per_channel=False)
        quantizer.quantize(save_dir=str(out_dir / "quantized"), quantization_config=qconfig)
        print(f"Quantized model saved to {out_dir / 'quantized'}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Export NER model to ONNX")
    parser.add_argument("--model-dir", type=Path, default=MODEL_DIR_DEFAULT)
    parser.add_argument("--out-dir", type=Path, default=ONNX_DIR_DEFAULT)
    parser.add_argument("--quantize", action="store_true", help="Apply INT8 quantization")
    args = parser.parse_args()

    if not args.model_dir.exists():
        raise SystemExit(f"Model directory not found: {args.model_dir}")

    export_onnx(args.model_dir, args.out_dir, quantize=args.quantize)


if __name__ == "__main__":
    main()
