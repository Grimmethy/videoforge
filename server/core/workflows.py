"""ComfyUI API graphs for image-to-video. Pure functions: easy to test, no network.

Two backends, both start from one still (the first frame):
  fun13b : Wan 2.1 Fun-InP 1.3B  -- small and fast (832x480, 16 fps)
  ti2v5b : Wan 2.2 TI2V 5B       -- bigger, sharper, 24 fps
"""

NEGATIVE = ("blurry, low quality, jpeg artifacts, distorted, deformed face, extra limbs, extra fingers, text, watermark, "
            "static, still image, photorealistic, 3d render, cgi, harsh digital sharpness, flicker, morphing")

BACKENDS = {
    "fun13b": {"label": "Wan 2.1 Fun-InP 1.3B (fast)", "unet": "wan2.1_fun_inp_1.3B_bf16.safetensors", "vae": "wan_2.1_vae.safetensors",
               "width": 832, "height": 480, "fps": 16, "steps": 30, "cfg": 6.0, "shift": 8.0},
    "ti2v5b": {"label": "Wan 2.2 TI2V 5B (better)", "unet": "wan2.2_ti2v_5B_fp16.safetensors", "vae": "wan2.2_vae.safetensors",
               "width": 960, "height": 544, "fps": 24, "steps": 24, "cfg": 5.0, "shift": 8.0},
}
TEXT_ENCODER = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"


def frames_for(seconds, fps):
    """Wan wants 4k+1 frames."""
    n = max(5, round(seconds * fps))
    return n - (n - 1) % 4


def build(backend, image_name, prompt, seconds=3.0, seed=1, prefix="videoforge/clip", negative=NEGATIVE, **over):
    b = dict(BACKENDS[backend], **{k: v for k, v in over.items() if v is not None})
    n = frames_for(seconds, b["fps"])
    g = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": b["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": TEXT_ENCODER, "type": "wan", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": b["vae"]}},
        "4": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["2", 0]}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": negative, "clip": ["2", 0]}},
        "8": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["1", 0], "shift": b["shift"]}},
    }
    if backend == "fun13b":
        g["7"] = {"class_type": "WanFunInpaintToVideo", "inputs": {
            "positive": ["5", 0], "negative": ["6", 0], "vae": ["3", 0], "width": b["width"], "height": b["height"],
            "length": n, "batch_size": 1, "start_image": ["4", 0]}}
        pos, neg, lat = ["7", 0], ["7", 1], ["7", 2]
    else:
        g["7"] = {"class_type": "Wan22ImageToVideoLatent", "inputs": {
            "vae": ["3", 0], "width": b["width"], "height": b["height"], "length": n, "batch_size": 1, "start_image": ["4", 0]}}
        pos, neg, lat = ["5", 0], ["6", 0], ["7", 0]
    g["9"] = {"class_type": "KSampler", "inputs": {
        "model": ["8", 0], "seed": int(seed), "steps": b["steps"], "cfg": b["cfg"], "sampler_name": "uni_pc", "scheduler": "simple",
        "positive": pos, "negative": neg, "latent_image": lat, "denoise": 1.0}}
    g["10"] = {"class_type": "VAEDecode", "inputs": {"samples": ["9", 0], "vae": ["3", 0]}}
    g["11"] = {"class_type": "CreateVideo", "inputs": {"images": ["10", 0], "fps": float(b["fps"])}}
    g["12"] = {"class_type": "SaveVideo", "inputs": {"video": ["11", 0], "filename_prefix": prefix, "format": "mp4", "codec": "h264"}}
    return g
