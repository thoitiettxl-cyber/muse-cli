"""Core driver: operate muse.ai chat UI over CDP (Playwright)."""
import base64
import os
import time

def cdp_url():
    if os.environ.get("MUSE_CDP"):
        return os.environ["MUSE_CDP"]
    try:
        try:
            from .accounts import active_account
        except ImportError:
            from accounts import active_account
        _name, account = active_account()
        return f"http://localhost:{account['port']}"
    except Exception:
        return "http://localhost:29229"


def connect(p):
    b = p.chromium.connect_over_cdp(cdp_url())
    pages = [pg for ctx in b.contexts for pg in ctx.pages if 'muse.ai' in pg.url]
    if not pages:
        raise RuntimeError("no muse.ai tab open in the browser")
    return pages[0]


def scroll_bottom(pg):
    pg.evaluate("""() => {
        const els = Array.from(document.querySelectorAll('*')).filter(e =>
            e.scrollHeight > e.clientHeight + 100 && e.clientHeight > 200);
        for (const e of els) e.scrollTop = e.scrollHeight;
        window.scrollTo(0, document.body.scrollHeight);
    }""")


def video_states(pg):
    """list of {index, width, dur, src} for every <video>; width 0 until metadata loads"""
    return pg.evaluate("""() => Array.from(document.querySelectorAll('video')).map((v, i) => ({
        index: i, width: v.videoWidth, dur: v.duration || 0,
        src: v.getAttribute('src') || ''
    }))""")


def real_videos(pg):
    return [v for v in video_states(pg) if v["width"] >= 640]


def login_state(pg):
    body = pg.inner_text('body')[:4000]
    return {
        "login_page": "Log in or create an account" in body,
        "chat_ready": bool(pg.query_selector('textarea')),
    }


def send_prompt(pg, image_path, prompt):
    fi = pg.query_selector('input[type=file]')
    if not fi:
        raise RuntimeError("no file input found — not on chat page?")
    if image_path:
        fi.set_input_files(image_path)
        pg.wait_for_timeout(2200)
    ta = pg.query_selector('textarea')
    ta.fill(prompt)
    pg.wait_for_timeout(400)
    for bt in pg.query_selector_all('button'):
        if 'send' in (bt.get_attribute('aria-label') or '').lower():
            bt.click()
            return
    ta.focus()
    pg.keyboard.press('Enter')


def wait_new_video(pg, known_srcs, timeout=480, poll=5, log=print):
    """poll until a real video appears whose src is not in known_srcs"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        scroll_bottom(pg)
        pg.wait_for_timeout(int(poll * 1000))
        for v in real_videos(pg):
            if v["src"] and v["src"] not in known_srcs:
                return v
        log("  …waiting for video")
    raise TimeoutError(f"no new video after {timeout}s")


def download_video_element(pg, index, out_path):
    src = pg.evaluate("(i) => document.querySelectorAll('video')[i].getAttribute('src')", index)
    if not src or not src.startswith('blob:'):
        raise RuntimeError(f"video {index} has no blob src")
    b64 = pg.evaluate("""async (url) => {
        const r = await fetch(url);
        const buf = await r.arrayBuffer();
        const bytes = new Uint8Array(buf);
        let bin = '';
        const chunk = 0x8000;
        for (let i = 0; i < bytes.length; i += chunk)
            bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
        return btoa(bin);
    }""", src)
    data = base64.b64decode(b64)
    with open(out_path, 'wb') as f:
        f.write(data)
    return len(data)


def generate(p, image_path, prompt, out_path, timeout=480, log=print):
    """one full generation cycle; returns dict result"""
    pg = connect(p)
    known = {v["src"] for v in video_states(pg)}
    send_prompt(pg, image_path, prompt)
    log("prompt sent")
    v = wait_new_video(pg, known, timeout=timeout, log=log)
    pg.wait_for_timeout(1500)
    size = download_video_element(pg, v["index"], out_path)
    return {"out": out_path, "bytes": size, "width": v["width"], "duration": v["dur"]}
