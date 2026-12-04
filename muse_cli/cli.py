"""muse-cli — agent-native CLI for operating muse.ai video generation."""
import json
import os
import sys

import click

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import connect, video_states, real_videos, download_video_element
from core import generate as core_generate  # noqa
from accounts import active_account, active_name, load_accounts, set_active
from shots import SHOTS, PREFIX  # noqa
from browser import launch as launch_browser


def emit(obj, human=False):
    if human:
        if isinstance(obj, dict):
            for k, v in obj.items():
                click.echo(f"{k}: {v}")
        else:
            click.echo(obj)
    else:
        click.echo(json.dumps(obj, ensure_ascii=False))


def log(msg):
    click.echo(f"  {msg}", err=True)


@click.group()
@click.option("--human", is_flag=True, help="human-readable output instead of JSON")
@click.pass_context
def cli(ctx, human):
    """Operate muse.ai video generation through the logged-in browser (CDP)."""
    ctx.ensure_object(dict)
    ctx.obj["human"] = human


@cli.command(name="open")
@click.option("--profile", default="muse01", help="persistent patchright profile name or directory")
@click.option("--port", default=29229, help="local CDP port")
@click.option("--url", default="https://muse.ai/")
@click.option("--restart", is_flag=True, help="close Chrome for this profile before opening")
@click.pass_context
def open_browser(ctx, profile, port, url, restart):
    """Open Chrome with a persistent profile and CDP enabled."""
    result = launch_browser(profile=profile, port=port, url=url, restart=restart)
    emit(result, ctx.obj["human"])


@cli.command(name="accounts")
@click.pass_context
def list_accounts(ctx):
    """List persistent Muse accounts and the active account."""
    active = active_name()
    rows = []
    for name, account in sorted(load_accounts().items()):
        rows.append({"name": name, "email": account.get("email"), "profile": account.get("profile"), "port": account.get("port"), "active": name == active})
    emit({"active": active, "accounts": rows}, ctx.obj["human"])


@cli.command(name="use")
@click.argument("name")
@click.option("--restart", is_flag=True, help="restart Chrome for the selected profile")
@click.pass_context
def use_account(ctx, name, restart):
    """Select the active Muse account and open its persistent browser profile."""
    account = set_active(name)
    result = launch_browser(profile=account["profile"], port=int(account["port"]), url="https://muse.ai/", restart=restart)
    result.update({"active": name, "email": account.get("email")})
    emit(result, ctx.obj["human"])


@cli.command()
@click.pass_context
def status(ctx):
    """Report login state and generated videos found in the chat."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        pg = connect(p)
        vids = real_videos(pg)
        emit({
            "logged_in": bool(pg.query_selector('textarea')),
            "real_videos": len(vids),
            "videos": [{"index": v["index"], "width": v["width"], "duration": v["dur"]} for v in vids],
        }, ctx.obj["human"])


@cli.command()
@click.option("--shot", help="named shot from the mosquito-gta table (S1..S8)")
@click.option("--image", type=click.Path(exists=True), help="first-frame image")
@click.option("--prompt", help="video prompt text")
@click.option("--out", required=True, type=click.Path(), help="output mp4 path")
@click.option("--timeout", default=480)
@click.pass_context
def generate(ctx, shot, image, prompt, out, timeout):
    """Generate one video from a first-frame image + prompt."""
    from playwright.sync_api import sync_playwright
    if shot:
        if shot not in SHOTS:
            raise click.UsageError(f"unknown shot {shot}; have {sorted(SHOTS)}")
        frame, prmpt = SHOTS[shot]
        image = image or os.path.join(os.environ.get("MUSE_FRAMES", os.path.expanduser("~/repos/mosquito-gta/frames")), frame + ".jpg")
        prompt = prompt or (PREFIX + prmpt)
    if not prompt:
        raise click.UsageError("need --prompt or --shot")
    with sync_playwright() as p:
        result = core_generate(p, image, prompt, out, timeout=timeout, log=log)
        result["shot"] = shot
        emit(result, ctx.obj["human"])


@cli.command()
@click.argument("shots", nargs=-1)
@click.option("--outdir", default=os.path.expanduser("~/repos/mosquito-gta/footage"))
@click.option("--skip-existing/--no-skip-existing", default=True)
@click.pass_context
def batch(ctx, shots, outdir, skip_existing):
    """Generate several named shots sequentially."""
    from playwright.sync_api import sync_playwright
    results = []
    with sync_playwright() as p:
        for shot in shots or sorted(SHOTS):
            out = os.path.join(outdir, f"{shot}.mp4")
            if skip_existing and os.path.exists(out) and os.path.getsize(out) > 500000:
                results.append({"shot": shot, "skipped": True, "out": out})
                continue
            frame, prmpt = SHOTS[shot]
            image = os.path.join(os.environ.get("MUSE_FRAMES", os.path.expanduser("~/repos/mosquito-gta/frames")), frame + ".jpg")
            try:
                r = core_generate(p, image, PREFIX + prmpt, out, log=log)
                r["shot"] = shot
            except Exception as e:
                r = {"shot": shot, "error": str(e)}
            results.append(r)
            emit(r, ctx.obj["human"])
    emit({"done": True, "results": len(results)}, ctx.obj["human"])


@cli.command()
@click.argument("index", type=int)
@click.option("--out", required=True, type=click.Path())
@click.pass_context
def download(ctx, index, out):
    """Download video element INDEX from the chat."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        pg = connect(p)
        size = download_video_element(pg, index, out)
        emit({"out": out, "bytes": size}, ctx.obj["human"])


def main():
    cli(obj={})


if __name__ == "__main__":
    main()
