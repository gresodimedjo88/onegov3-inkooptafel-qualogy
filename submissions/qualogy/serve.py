"""Start de Inkooptafel: de OpenFisca Web API en de wizard, met één commando.

    python submissions/qualogy/serve.py            # http://127.0.0.1:8000
    python submissions/qualogy/serve.py --port 9000

Wat draait er:
- /api/...           de OpenFisca Web API van het model (openfisca_inkooptafel)
- /api-eigen-beleid/...  dezelfde API met eigen beleid van de gemeente als reform ("Beleid als code")
- /content.json      de teksten voor de interface (geen beslislogica)
- /                  de wizard en de pagina's achter de schermen (web/)
"""

from __future__ import annotations

import argparse
from pathlib import Path

from flask import Flask, jsonify, send_from_directory
from openfisca_inkooptafel import CountryTaxBenefitSystem, inhoud
from openfisca_inkooptafel.reforms.eigen_beleid import EigenBeleid
from openfisca_web_api.app import create_app
from werkzeug.middleware.dispatcher import DispatcherMiddleware
from werkzeug.serving import run_simple

WEB = Path(__file__).resolve().parent / "web"


def maak_app():
    tbs = CountryTaxBenefitSystem()
    voorkant = Flask(__name__, static_folder=None)
    voorkant.json.ensure_ascii = False
    content = inhoud.bouw(tbs)

    @voorkant.route("/content.json")
    def content_json():
        return jsonify(content)

    @voorkant.route("/")
    def index():
        return send_from_directory(WEB, "index.html")

    @voorkant.route("/<path:pad>")
    def bestand(pad):
        return send_from_directory(WEB, pad)

    return DispatcherMiddleware(voorkant, {
        "/api": create_app(tbs, welcome_message="OpenFisca Web API van de Inkooptafel"),
        "/api-eigen-beleid": create_app(EigenBeleid(tbs), welcome_message="Inkooptafel met eigen beleid (reform)"),
    })


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    app = maak_app()
    print(f"Inkooptafel draait op http://{args.host}:{args.port}  (OpenFisca API: /api/spec)")
    run_simple(args.host, args.port, app, threaded=True)


if __name__ == "__main__":
    main()
