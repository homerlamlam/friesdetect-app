"""Optional reproduction of models/prompts.npy. Needs tokenizers==0.22.2 at build-time only."""
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer
from setup_models import MODELS, CLIP, fetch

FOOD = ["a single french fry", "some french fries", "a golden fried potato stick", "a crinkle cut french fry"]
OTHER = ["a piece of packaging", "a wooden table", "food wrapper", "an empty countertop", "a tray",
         "a printed logo", "a stick", "a human finger", "a yellow object", "a utensil", "a banana",
         "a plain background", "a cartoon", "bread", "an orange carrot", "a piece of paper"]
if __name__ == "__main__":
    tmp = MODELS.parent / "tmp"
    fetch(tmp / "tokenizer.json", CLIP + "tokenizer.json",
          "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd")
    fetch(tmp / "clip_text.onnx", CLIP + "onnx/text_model_quantized.onnx",
          "73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a")
    tok = Tokenizer.from_file(str(tmp / "tokenizer.json"))
    model = ort.InferenceSession(str(tmp / "clip_text.onnx"), providers=["CPUExecutionProvider"])
    vectors = []
    for obj in FOOD + OTHER:
        ids = tok.encode("a close-up photo of " + obj).ids
        vec = model.run(None, {"input_ids": np.int64([ids])})[0][0]
        vectors.append(vec / np.linalg.norm(vec))
    np.save(MODELS / "prompts.npy", vectors)
