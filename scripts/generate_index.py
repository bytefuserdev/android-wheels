import sys
from android_wheels.cli import main
main(["generate-index", *sys.argv[1:]])
