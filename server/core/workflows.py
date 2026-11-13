"""ComfyUI API graphs for image-to-video. Pure functions: easy to test, no network.

Two backends, both start from one still (the first frame):
  fun13b : Wan 2.1 Fun-InP 1.3B  -- small and fast (832x480, 16 fps)
  ti2v5b : Wan 2.2 TI2V 5B       -- bigger, sharper, 24 fps
  i2v14b : Wan 2.2 I2V 14B       -- two experts, best and slow;  i2v14b_fast: the same with LightX2V 4-step LoRAs
"""

NEGATIVE = ("blurry, low quality, jpeg artifacts, distorted, deformed face, extra limbs, extra fingers, text, watermark, "
            "static, still image, photorealistic, 3d render, cgi, harsh digital sharpness, flicker, morphing")

BACKENDS = {
    "fun13b": {"label": "Wan 2.1 Fun-InP 1.3B (fast)", "unet": "wan2.1_fun_inp_1.3B_bf16.safetensors", "vae": "wan_2.1_vae.safetensors",
               "width": 832, "height": 480, "fps": 16, "steps": 30, "cfg": 6.0, "shift": 8.0},
    "ti2v5b": {"label": "Wan 2.2 TI2V 5B (better)", "unet": "wan2.2_ti2v_5B_fp16.safetensors", "vae": "wan2.2_vae.safetensors",
               "width": 960, "height": 544, "fps": 24, "steps": 24, "cfg": 5.0, "shift": 8.0},
    "i2v14b": {"label": "Wan 2.2 I2V 14B (best, slow)", "unet": "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors",
               "unet_low": "wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", "vae": "wan_2.1_vae.safetensors",
               "width": 832, "height": 480, "fps": 16, "steps": 20, "cfg": 3.5, "shift": 8.0},
    # The same two experts with a LightX2V 4-step distill LoRA on each (ComfyUI/models/loras): 8 steps at cfg 1 instead of 20 at cfg 3.5. The even
    # split of steps (4 high, 4 low) and shift 8 with euler/simple are what those LoRAs are built for; the price is somewhat less motion.
    "i2v14b_fast": {"label": "Wan 2.2 I2V 14B fast (LightX2V 4-step)", "unet": "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors",
                    "unet_low": "wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", "vae": "wan_2.1_vae.safetensors",
                    "lora_high": "wan2.2_i2v_A14b_high_noise_lora_rank64_lightx2v_4step_1022.safetensors",
                    "lora_low": "wan2.2_i2v_A14b_low_noise_lora_rank64_lightx2v_4step_1022.safetensors",
                    "width": 832, "height": 480, "fps": 16, "steps": 8, "cfg": 1.0, "shift": 8.0},
}
TEXT_ENCODER = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"

# A clip is landscape (the sizes above) or portrait (the same size turned on its side: 480x832, 544x960), the shape of a vertical Reel.
# Wan wants multiples of 16 and both orientations are.
ORIENTATIONS = ("landscape", "portrait")


def size_for(backend, orientation="landscape"):
    """(width, height) a backend renders at in the given orientation."""
    if backend not in BACKENDS:
        raise ValueError("unknown backend %r (have: %s)" % (backend, ", ".join(BACKENDS)))
    if orientation not in ORIENTATIONS:
        raise ValueError("unknown orientation %r (have: %s)" % (orientation, ", ".join(ORIENTATIONS)))
    w, h = BACKENDS[backend]["width"], BACKENDS[backend]["height"]
    return (h, w) if orientation == "portrait" else (w, h)


def frames_for(seconds, fps):
    """Wan wants 4k+1 frames."""
    n = max(5, round(seconds * fps))
    return n - (n - 1) % 4


def build(backend, image_name, prompt, seconds=3.0, seed=1, prefix="videoforge/clip", negative=NEGATIVE, orientation="landscape", **over):
    w, h = size_for(backend, orientation)
    b = {**BACKENDS[backend], "width": w, "height": h, **{k: v for k, v in over.items() if v is not None}}   # an explicit width/height still wins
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
    if "unet_low" in b:        # the two-expert 14B family (i2v14b and i2v14b_fast)
        return _build_14b(g, b, n, seed, prefix)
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


def _build_14b(g, b, n, seed, prefix):
    """Wan 2.2 14B image-to-video is two experts: the high-noise model lays out composition and motion for the
    first half of the steps, the low-noise model then refines detail. Two KSamplerAdvanced passes share one
    schedule (leftover noise handed from the first to the second)."""
    half = b["steps"] // 2
    g["13"] = {"class_type": "UNETLoader", "inputs": {"unet_name": b["unet_low"], "weight_dtype": "default"}}
    # optional LoRA per expert (core LoraLoaderModelOnly), between the loader and ModelSamplingSD3; no lora keys = the graph is exactly as before
    model_hi, model_lo = ["1", 0], ["13", 0]
    if b.get("lora_high"):
        g["16"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": model_hi, "lora_name": b["lora_high"], "strength_model": 1.0}}
        model_hi = ["16", 0]
    if b.get("lora_low"):
        g["17"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": model_lo, "lora_name": b["lora_low"], "strength_model": 1.0}}
        model_lo = ["17", 0]
    g["8"] = {"class_type": "ModelSamplingSD3", "inputs": {"model": model_hi, "shift": b["shift"]}}
    g["14"] = {"class_type": "ModelSamplingSD3", "inputs": {"model": model_lo, "shift": b["shift"]}}
    g["7"] = {"class_type": "WanImageToVideo", "inputs": {
        "positive": ["5", 0], "negative": ["6", 0], "vae": ["3", 0], "width": b["width"], "height": b["height"],
        "length": n, "batch_size": 1, "start_image": ["4", 0]}}
    common = {"sampler_name": "euler", "scheduler": "simple", "positive": ["7", 0], "negative": ["7", 1],
              "noise_seed": int(seed), "steps": b["steps"]}
    # one cfg for both experts unless the backend names cfg_high / cfg_low (the slow-but-livelier mixed setup the LightX2V guide describes)
    g["9"] = {"class_type": "KSamplerAdvanced", "inputs": {
        **common, "cfg": b.get("cfg_high", b["cfg"]), "model": ["8", 0], "add_noise": "enable", "latent_image": ["7", 2], "start_at_step": 0, "end_at_step": half,
        "return_with_leftover_noise": "enable"}}
    g["15"] = {"class_type": "KSamplerAdvanced", "inputs": {
        **common, "cfg": b.get("cfg_low", b["cfg"]), "model": ["14", 0], "add_noise": "disable", "latent_image": ["9", 0], "start_at_step": half, "end_at_step": 10000,
        "return_with_leftover_noise": "disable"}}
    g["10"] = {"class_type": "VAEDecode", "inputs": {"samples": ["15", 0], "vae": ["3", 0]}}
    g["11"] = {"class_type": "CreateVideo", "inputs": {"images": ["10", 0], "fps": float(b["fps"])}}
    g["12"] = {"class_type": "SaveVideo", "inputs": {"video": ["11", 0], "filename_prefix": prefix, "format": "mp4", "codec": "h264"}}
    return g
