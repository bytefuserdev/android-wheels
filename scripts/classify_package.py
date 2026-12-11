import argparse
import json
from android_wheels.inspection import inspect_sdist

parser = argparse.ArgumentParser()
parser.add_argument("sdist")
args = parser.parse_args()
print(json.dumps(inspect_sdist(args.sdist), indent=2))
