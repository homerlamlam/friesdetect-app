"""Download SAM 2.1 Tiny and CLIP ONNX weights once. No network needed at inference."""
from hashlib import sha256
from pathlib import Path
import shutil
import urllib.request

MODELS = Path(__file__).resolve().parent / "models"
SOURCE = "https://huggingface.co/onnx-community/sam2.1-hiera-tiny-ONNX/resolve/b9034919d2d898944252ac8984061e0efa48ed21/onnx/"
CLIP = "https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/6b7c523703ae26e39be4b03774966f8571c7f523/"
HASHES = {
    "clip.onnx": "583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299",
    "vision_encoder.onnx": "4f30aacd3aaefbca81a0b7fe4c1fc96345570ea0a6f80ced599493d1b3be2e8c",
    "vision_encoder.onnx_data": "e83df9866a5afe68ea7f0f721f18f65137fc3acbf0da1c74e946d363e09c69cc",
    "prompt_encoder_mask_decoder.onnx": "874414704c5d686db7d206a35f6e15d26563d50c8c4468fccc6739bd7e491dcf",
    "prompt_encoder_mask_decoder.onnx_data": "e9874d900dd4134ed60eab1e97910327c2419e0b2954485d8fd6e7f1a1470f47",
}


def fetch(path, url, digest):
    if path.is_file() and sha256(path.read_bytes()).hexdigest() == digest:
        return
    path.parent.mkdir(exist_ok=True)
    temp = path.with_suffix(".part")
    print("Downloading", path.name, flush=True)
    with urllib.request.urlopen(url, timeout=120) as response, temp.open("wb") as out:
        shutil.copyfileobj(response, out)
    if sha256(temp.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Checksum mismatch for {path.name}")
    temp.replace(path)


def install():
    for name, digest in HASHES.items():
        url = CLIP + "onnx/vision_model_quantized.onnx" if name == "clip.onnx" else SOURCE + name
        fetch(MODELS / name, url, digest)


if __name__ == "__main__":
    install()
