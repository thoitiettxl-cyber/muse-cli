"""Muse.ai batch driver — generate shots via the logged-in chat UI."""
import base64
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FOOTAGE = os.path.join(ROOT, "footage")
FRAMES = os.path.join(ROOT, "frames")

SHOTS = {
    "S1": ("F1", "Macro close-up, camera very low near the skin: a small black mosquito crawls slowly across the thigh of a sleeping young East Asian woman with long black hair in a mint-green lace summer dress, lying on a white bed in a bright garden bedroom. Shallow depth of field, soft morning light, white linen sheets. The mosquito's legs and wings are clearly visible as it crawls a few centimeters, occasional wing twitch. Camera almost static with an extremely slow push-in. She sleeps motionless. No text, no watermark, no extra people."),
    "S2": ("F2", "Wide static master shot: a young East Asian woman with long black hair in a mint-green lace summer dress napping on a white bed in a bright garden bedroom, lush balcony plants behind. A ginger cat sits upright on a rattan stool beside the bed, watching intently. Halfway through, the woman shifts in her sleep — she rolls slightly, her arm moving across the sheets, fabric rustling — then settles still again. The cat's ears perk up. Soft morning daylight, gentle fabric motion. Camera fixed, no cuts. No text, no watermark."),
    "S3": ("F3", "Macro close-up of a woman's bare foot and ankle resting on white bedsheets, bright garden bedroom softly blurred behind. A small black mosquito crawls up the ankle bone, pauses, then takes off and flies upward out of frame along the leg. Sharp insect detail, shallow depth of field, soft morning light. Camera static, macro lens. No text, no watermark, no extra people."),
    "S4": ("F4", "Inside a dark narrow tunnel of translucent mint-green fabric: soft woven textile walls glowing dimly around, and far ahead a bright oval opening fringed with white lace, daylight flooding through it. A small mosquito silhouette flies steadily through the fabric tunnel toward the bright opening, wings a faint blur, fabric fibers drifting past. Continuous forward motion, no cuts. Dreamlike soft focus, backlit. No text, no watermark."),
    "S5": ("F5", "Macro close-up of the lace neckline and collarbone of a sleeping young East Asian woman in a mint-green lace dress, soft morning light. A small black mosquito flies in and lands gently on the lace at her collarbone, wings folding. In the blurred background a ginger cat watches motionless. Her chest rises and falls slowly with breath. Camera static macro, very shallow depth of field. No text, no watermark."),
    "S6": ("F6", "A small mosquito silhouette flies into a dark shaded hollow beneath dark hair and shadowed skin, heading toward a glaring bright circular backlight deep inside, like flying into a dark cave toward light. It circles the bright glare once, then turns and flies back out toward the foreground darkness. Strong backlight, high contrast, lens flare, dust particles in the light beam. Continuous shot. No text, no watermark."),
    "S7": ("F7", "Slow push-in toward the peaceful sleeping face of a young East Asian woman with long black hair in a mint lace dress, lying on a white pillow in a bright garden bedroom, a ginger cat blurred in the background. A tiny mosquito enters frame flying toward her face in a smooth path, growing slightly larger as it approaches. Camera slowly dollies in, no cuts, soft morning light. No text, no watermark."),
    "S8": ("F8", "Extreme close-up of a sleeping young East Asian woman's face on a white pillow: a small black mosquito stands on her cheek beside her nose, wings twitching, in sharp macro detail. Suddenly her hand sweeps into frame from above in a fast slapping motion toward the camera, heavy motion blur, and covers the lens. Fast abrupt action at the end after a still start. No text, no watermark."),
}

PREFIX = "Create a 16:9 video using this image as the exact first frame: "


def connect(p):
    b = p.chromium.connect_over_cdp('http://localhost:29229')
    return [pg for ctx in b.contexts for pg in ctx.pages if 'muse.ai' in pg.url][0]


def real_video_indexes(pg):
    """indexes of <video> that are generated content (720p), not UI artifacts"""
    infos = pg.evaluate("""() => Array.from(document.querySelectorAll('video')).map(v => v.videoWidth)""")
    return [i for i, w in enumerate(infos) if w and w >= 640]


def count_videos(pg):
    return len(real_video_indexes(pg))


def download_video(pg, index, out_path):
    src = pg.evaluate("(i) => document.querySelectorAll('video')[i].getAttribute('src')", index)
    if not src or not src.startswith('blob:'):
        raise RuntimeError(f"video {index} src not a blob: {src}")
    b64 = pg.evaluate("""async (url) => {
        const r = await fetch(url);
        const buf = await r.arrayBuffer();
        const bytes = new Uint8Array(buf);
        let bin = '';
        const chunk = 0x8000;
        for (let i = 0; i < bytes.length; i += chunk) {
            bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
        }
        return btoa(bin);
    }""", src)
    data = base64.b64decode(b64)
    with open(out_path, 'wb') as f:
        f.write(data)
    return len(data)


def generate_shot(pg, shot, prompt, frame, log):
    before = count_videos(pg)
    fi = pg.query_selector('input[type=file]')
    fi.set_input_files(os.path.join(FRAMES, frame + ".jpg"))
    pg.wait_for_timeout(2000)
    ta = pg.query_selector('textarea')
    ta.fill(PREFIX + prompt)
    pg.wait_for_timeout(400)
    btns = pg.query_selector_all('button')
    sent = False
    for bt in btns:
        if 'send' in (bt.get_attribute('aria-label') or '').lower():
            bt.click()
            sent = True
            break
    if not sent:
        ta.focus()
        pg.keyboard.press('Enter')
    log(f"{shot}: sent, waiting for video (have {before})")
    deadline = time.time() + 480
    while time.time() < deadline:
        pg.wait_for_timeout(5000)
        if count_videos(pg) > before:
            pg.wait_for_timeout(2500)
            idx = real_video_indexes(pg)[-1]
            out = os.path.join(FOOTAGE, f"{shot}.mp4")
            size = download_video(pg, idx, out)
            log(f"{shot}: downloaded {size} bytes -> {out}")
            return True
    log(f"{shot}: TIMEOUT waiting for video")
    return False


def main():
    from playwright.sync_api import sync_playwright
    only = sys.argv[1:] or list(SHOTS)
    def log(msg):
        print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)
    with sync_playwright() as p:
        pg = connect(p)
        for shot in only:
            if shot not in SHOTS:
                log(f"unknown shot {shot}")
                continue
            frame, prompt = SHOTS[shot]
            out = os.path.join(FOOTAGE, f"{shot}.mp4")
            if os.path.exists(out) and os.path.getsize(out) > 100000:
                log(f"{shot}: exists, skipping")
                continue
            try:
                generate_shot(pg, shot, prompt, frame, log)
            except Exception as e:
                log(f"{shot}: ERROR {e}")
        log("batch done")


if __name__ == "__main__":
    main()
