"""Export Aurora's Cool Blue colorway without changing a single mascot outline.

The approved raster masters already include separate optical crops and masks.
Use the tracked originals at the pinned public revision as input on every run.
"""
import io
import subprocess
from pathlib import Path

from PIL import Image, ImageChops, ImageColor

ROOT = Path(__file__).resolve().parents[2]
SOURCE = "69931af7f578ba07e68f0c80620348914108e49f"
WEB = ROOT / "app/native/internal/web/assets/app"
DESKTOP = ROOT / "app/desktop/icons"
IOS = ROOT / "app/ios"
CATALOG = IOS / "ios/App/App/Assets.xcassets"


def original(path):
    ref = f"{SOURCE}:{path.relative_to(ROOT).as_posix()}"
    return Image.open(io.BytesIO(subprocess.check_output(["git", "show", ref], cwd=ROOT)))


def palette(stops):
    table = []
    for (a, lo), (b, hi) in zip(stops, stops[1:]):
        first, last = ImageColor.getrgb(lo), ImageColor.getrgb(hi)
        for value in range(a, b):
            t = (value - a) / (b - a)
            table.extend(round(x + t * (y - x)) for x, y in zip(first, last))
    return table + list(ImageColor.getrgb(stops[-1][1]))


BLUE = palette([(0, "#08192e"), (20, "#102a49"), (45, "#1f5287"), (82, "#4385b8"),
                (150, "#85b6da"), (172, "#aed3ef"), (235, "#d7efff"), (255, "#f2faff")])
WHITE = palette([(0, "#0b203b"), (55, "#285784"), (120, "#89adc9"),
                 (175, "#c2d7e7"), (210, "#e9f2f9"), (234, "#fbfdff"), (255, "#ffffff")])


def colorize(image):
    # Warm ivory in the approved art identifies the face. The old neutral tile
    # and graphite tail follow the blue curve, including the original shadows.
    rgb = image.convert("RGB")
    red, green, _ = rgb.split()
    warmth = ImageChops.subtract(red, green).point(lambda x: min(255, max(0, (x - 3) * 36)))
    luminance = rgb.convert("L")
    def tones(table):
        colored = luminance.copy()
        colored.putpalette(table)
        return colored.convert("RGB")
    result = Image.composite(tones(WHITE), tones(BLUE), warmth)
    if "A" in image.getbands():
        result.putalpha(image.getchannel("A"))
    return result


def main():
    for path in sorted([*WEB.glob("icon*.png"), *DESKTOP.glob("*.png"),
                        IOS / "brand/icon-1024.png", IOS / "www/icon.png"]):
        colorize(original(path)).save(path, optimize=True)
    for path in (WEB / "favicon.ico", DESKTOP / "icon.ico"):
        source = original(path)
        sizes = sorted(source.ico.sizes())
        frames = [colorize(source.ico.getimage(size)) for size in sizes]
        frames[-1].save(path, sizes=sizes, append_images=frames[:-1])
    mac = DESKTOP / "icon.icns"
    source = original(mac)
    frames = {frame.width: frame for frame in
              (colorize(source.icns.getimage(size)) for size in source.info["sizes"])}
    frames[max(frames)].save(mac, append_images=list(frames.values()))
    icon = Image.open(IOS / "brand/icon-1024.png").convert("RGB")
    icon.save(CATALOG / "AppIcon.appiconset/AppIcon-512@2x.png", optimize=True)
    splash = Image.new("RGB", (2732, 2732), "#f5faff")
    splash.paste(icon.resize((360, 360), Image.Resampling.LANCZOS), (1186, 1186))
    for path in sorted((CATALOG / "Splash.imageset").glob("*.png")):
        splash.save(path, optimize=True)


if __name__ == "__main__":
    main()
