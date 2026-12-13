import argparse
import base64
import io
import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from PIL import Image

from .. import config
from ..pipeline import run_pipeline
from ..presets import PRESETS

INDEX_HTML = Path(__file__).with_name("index.html")

DEFAULTS = {
    "width": config.WIDTH,
    "height": None,
    "scale": config.SCALE,
    "min_colors_per_region": config.MIN_COLORS_PER_REGION,
    "max_colors_per_region": config.MAX_COLORS_PER_REGION,
    "spatial_radius": config.SPATIAL_RADIUS,
    "color_radius": config.COLOR_RADIUS,
    "segmentation_max_dimension": 500,
    "min_region_size": config.MIN_REGION_SIZE,
    "borders": False,
    "border_size": config.BORDER_SIZE,
    "border_color": config.BORDER_COLOR,
    "max_deviation": config.MAX_DEVIATION,
    "min_boundary_length": config.MIN_BOUNDARY_LENGTH,
    "saturation": config.SATURATION,
    "contrast": config.CONTRAST,
    "dither": False,
    "dither_strength": config.STRENGTH,
    "blur_radius": config.BLUR_RADIUS,
    "light_strength": config.LIGHT_STRENGTH,
    "reapply_strength": config.REAPPLY_STRENGTH,
}

INT_KEYS = {
    "width", "height", "scale", "min_colors_per_region", "max_colors_per_region",
    "spatial_radius", "color_radius", "segmentation_max_dimension", "min_region_size",
    "border_size", "max_deviation", "min_boundary_length", "blur_radius",
}
FLOAT_KEYS = {"saturation", "contrast", "dither_strength", "light_strength", "reapply_strength"}
BOOL_KEYS = {"borders", "dither"}


def build_params(raw):
    params = dict(DEFAULTS)
    for key, value in raw.items():
        if key not in DEFAULTS:
            continue
        if key in INT_KEYS:
            params[key] = int(value) if value not in (None, "") else None
        elif key in FLOAT_KEYS:
            params[key] = float(value)
        elif key in BOOL_KEYS:
            params[key] = bool(value)
        else:
            params[key] = str(value)
    return params


def pixelate(image_bytes, raw_params):
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    params = build_params(raw_params)
    if params["height"] is None:
        params["height"] = max(1, int(image.height * (params["width"] / image.width)))

    result = run_pipeline(image=image, **params)

    out = io.BytesIO()
    result.save(out, format="PNG")
    return out.getvalue()


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, INDEX_HTML.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/config":
            body = json.dumps({"defaults": DEFAULTS, "presets": PRESETS}).encode()
            self._send(200, body, "application/json")
        else:
            self._send(404, b"not found", "text/plain")

    def do_POST(self):
        if self.path != "/pixelate":
            self._send(404, b"not found", "text/plain")
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length))
            image_bytes = base64.b64decode(payload["image"].split(",", 1)[-1])
            png = pixelate(image_bytes, payload.get("params", {}))
            self._send(200, png, "image/png")
        except Exception as error:
            self._send(400, str(error).encode(), "text/plain; charset=utf-8")

    def log_message(self, format, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description="Run the Pixelator web UI")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}"
    print(f"Pixelator UI running at {url}  (ctrl+c to stop)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
