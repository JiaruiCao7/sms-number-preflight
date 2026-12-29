import json
from importlib.resources import files


def settings(section):
    return json.loads(
        files(__package__).joinpath("experiment.json").read_text(encoding="utf8")
    )[section]
